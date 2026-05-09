import yaml
import json
import logging
import asyncio
from pathlib import Path
from datetime import datetime
from playwright.async_api import async_playwright, Page, Browser

from core.models import ScraperResult, UsageRecord, CreditPlan
from core.credit_calculator import calculate_credit_cost

logger = logging.getLogger(__name__)

SELECTORS_PATH = Path(__file__).parent.parent / "playwright_selectors.yaml"
SCREENSHOT_DIR = Path(__file__).parent.parent / "data" / "screenshots"
COOKIE_PATH = Path(__file__).parent.parent / "data" / "cookies.json"


class MiMoScraper:
    """Playwright抓取器：从MiMo控制台获取token用量和配额信息"""

    def __init__(self, headless: bool = True, timeout: int = 30000):
        self.headless = headless
        self.timeout = timeout
        self.selectors = self._load_selectors()
        self._playwright = None
        self._browser = None

    def _load_selectors(self) -> dict:
        if SELECTORS_PATH.exists():
            with open(SELECTORS_PATH, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        logger.warning(f"选择器配置文件不存在: {SELECTORS_PATH}")
        return {}

    async def start(self):
        self._playwright = await async_playwright().start()
        self._browser = await self._playwright.chromium.launch(
            headless=self.headless
        )

    async def stop(self):
        if self._browser:
            await self._browser.close()
        if self._playwright:
            await self._playwright.stop()

    async def _new_page(self) -> Page:
        context = await self._browser.new_context(
            viewport={"width": 1280, "height": 800},
            locale="zh-CN",
        )
        # 尝试加载已保存的cookie
        if COOKIE_PATH.exists():
            try:
                with open(COOKIE_PATH, "r", encoding="utf-8") as f:
                    cookies = json.load(f)
                await context.add_cookies(cookies)
                logger.info("已加载保存的cookie")
            except Exception as e:
                logger.warning(f"加载cookie失败: {e}")

        page = await context.new_page()
        page.set_default_timeout(self.timeout)
        return page

    async def _save_cookies(self, page: Page):
        try:
            cookies = await page.context.cookies()
            COOKIE_PATH.parent.mkdir(parents=True, exist_ok=True)
            with open(COOKIE_PATH, "w", encoding="utf-8") as f:
                json.dump(cookies, f, ensure_ascii=False)
            logger.info("Cookie已保存")
        except Exception as e:
            logger.warning(f"保存cookie失败: {e}")

    async def _screenshot_on_error(self, page: Page, name: str):
        try:
            SCREENSHOT_DIR.mkdir(parents=True, exist_ok=True)
            ts = datetime.now().strftime("%Y%m%d_%H%M%S")
            path = SCREENSHOT_DIR / f"{name}_{ts}.png"
            await page.screenshot(path=str(path), full_page=True)
            logger.info(f"错误截图已保存: {path}")
        except Exception as e:
            logger.warning(f"保存截图失败: {e}")

    async def _try_select(self, page: Page, selector_str: str, timeout: int = 5000):
        """尝试多个选择器（逗号分隔），返回第一个匹配的元素"""
        selectors = [s.strip() for s in selector_str.split(",")]
        for sel in selectors:
            try:
                el = await page.wait_for_selector(sel, timeout=timeout)
                if el:
                    return el
            except Exception:
                continue
        return None

    async def _is_logged_in(self, page: Page) -> bool:
        """检查是否已登录"""
        try:
            await page.goto("https://platform.xiaomimimo.com/#/console/usage",
                            wait_until="networkidle", timeout=15000)
            await asyncio.sleep(2)
            # 如果没有跳转到登录页，说明已登录
            current_url = page.url
            return "login" not in current_url.lower()
        except Exception:
            return False

    async def login(self, phone: str = None, password: str = None) -> bool:
        """登录MiMo控制台

        如果提供了phone/password则用账号密码登录
        否则尝试使用已保存的cookie
        """
        page = await self._new_page()
        try:
            # 先尝试cookie登录
            if not phone:
                is_logged = await self._is_logged_in(page)
                if is_logged:
                    await self._save_cookies(page)
                    logger.info("Cookie登录成功")
                    return True
                logger.info("Cookie已过期，需要重新登录")
                return False

            # 账号密码登录
            login_cfg = self.selectors.get("login", {})
            login_url = login_cfg.get("url", "https://platform.xiaomimimo.com/#/login")
            selectors = login_cfg.get("selectors", {})

            await page.goto(login_url, wait_until="networkidle")
            await asyncio.sleep(2)

            # 输入手机号
            phone_sel = selectors.get("phone_input", 'input[type="tel"]')
            phone_el = await self._try_select(page, phone_sel)
            if phone_el:
                await phone_el.fill(phone)
            else:
                logger.error("找不到手机号输入框")
                await self._screenshot_on_error(page, "login_no_phone_input")
                return False

            # 输入密码
            pwd_sel = selectors.get("password_input", 'input[type="password"]')
            pwd_el = await self._try_select(page, pwd_sel)
            if pwd_el:
                await pwd_el.fill(password)
            else:
                logger.error("找不到密码输入框")
                return False

            # 点击登录
            btn_sel = selectors.get("login_button", 'button[type="submit"]')
            btn_el = await self._try_select(page, btn_sel)
            if btn_el:
                await btn_el.click()
            else:
                logger.error("找不到登录按钮")
                return False

            await asyncio.sleep(5)

            # 检查是否登录成功
            if "login" not in page.url.lower():
                await self._save_cookies(page)
                logger.info("账号密码登录成功")
                return True

            logger.error("登录失败，请检查账号密码")
            await self._screenshot_on_error(page, "login_failed")
            return False
        except Exception as e:
            logger.error(f"登录异常: {e}")
            await self._screenshot_on_error(page, "login_error")
            return False
        finally:
            await page.context.close()

    async def scrape_usage(self) -> ScraperResult:
        """抓取token用量数据"""
        page = await self._new_page()
        try:
            usage_cfg = self.selectors.get("usage_page", {})
            usage_url = usage_cfg.get("url",
                                      "https://platform.xiaomimimo.com/#/console/usage")
            selectors = usage_cfg.get("selectors", {})

            await page.goto(usage_url, wait_until="networkidle")
            await asyncio.sleep(3)

            # 检查是否需要登录
            if "login" in page.url.lower():
                return ScraperResult(success=False, error="未登录或cookie已过期")

            records = []

            # 尝试从表格抓取
            table_sel = selectors.get("usage_table", "table")
            table = await self._try_select(page, table_sel, timeout=10000)
            if table:
                rows_sel = selectors.get("usage_rows", "table tbody tr")
                rows = await page.query_selector_all(rows_sel)
                for row in rows:
                    cells = await row.query_selector_all("td")
                    if len(cells) >= 5:
                        try:
                            date_text = (await cells[selectors.get("date_column", 0)].inner_text()).strip()
                            model = (await cells[selectors.get("model_column", 1)].inner_text()).strip()
                            input_tok = self._parse_number(
                                await cells[selectors.get("input_tokens_column", 2)].inner_text())
                            output_tok = self._parse_number(
                                await cells[selectors.get("output_tokens_column", 3)].inner_text())
                            total_tok = self._parse_number(
                                await cells[selectors.get("total_tokens_column", 4)].inner_text())

                            if total_tok > 0:
                                credit = calculate_credit_cost(model, total_tok)
                                records.append(UsageRecord(
                                    model=model,
                                    prompt_tokens=input_tok,
                                    completion_tokens=output_tok,
                                    total_tokens=total_tok,
                                    credit_cost=credit,
                                    source="scraper"
                                ))
                        except Exception as e:
                            logger.warning(f"解析行数据失败: {e}")
                            continue

            if records:
                await self._save_cookies(page)
                return ScraperResult(success=True, usage_records=records)

            # 备用：尝试卡片式选择器
            cards_sel = selectors.get("fallback_usage_cards", ".stat-card")
            cards = await page.query_selector_all(cards_sel)
            if cards:
                logger.info(f"找到 {len(cards)} 个数据卡片（备用模式）")
                # 尝试从卡片中提取数据
                for card in cards:
                    text = await card.inner_text()
                    logger.debug(f"卡片内容: {text}")

            await self._save_cookies(page)
            return ScraperResult(
                success=len(records) > 0,
                usage_records=records,
                error="未找到数据" if not records else None
            )

        except Exception as e:
            logger.error(f"抓取用量失败: {e}")
            await self._screenshot_on_error(page, "usage_scrape_error")
            return ScraperResult(success=False, error=str(e))
        finally:
            await page.context.close()

    async def scrape_plan(self) -> ScraperResult:
        """抓取Credit Plan配额信息"""
        page = await self._new_page()
        try:
            plan_cfg = self.selectors.get("plan_page", {})
            plan_url = plan_cfg.get("url",
                                    "https://platform.xiaomimimo.com/#/console/plan-manage")
            selectors = plan_cfg.get("selectors", {})

            await page.goto(plan_url, wait_until="networkidle")
            await asyncio.sleep(3)

            if "login" in page.url.lower():
                return ScraperResult(success=False, error="未登录")

            plan = None

            # 尝试抓取各项数据
            total_sel = selectors.get("total_credits", ".total-credits")
            total_el = await self._try_select(page, total_sel, timeout=8000)
            if total_el:
                total_text = await total_el.inner_text()
                total_credits = self._parse_number(total_text)

                used_sel = selectors.get("used_credits", ".used-credits")
                used_el = await self._try_select(page, used_sel)
                used_credits = self._parse_number(
                    await used_el.inner_text()) if used_el else 0.0

                remaining_sel = selectors.get("remaining_credits", ".remaining-credits")
                remaining_el = await self._try_select(page, remaining_sel)
                remaining_credits = self._parse_number(
                    await remaining_el.inner_text()) if remaining_el else total_credits - used_credits

                expiry_sel = selectors.get("expiry_date", ".expiry-date")
                expiry_el = await self._try_select(page, expiry_sel)
                expiry_text = (await expiry_el.inner_text()).strip() if expiry_el else None

                plan = CreditPlan(
                    total_credits=total_credits,
                    used_credits=used_credits,
                    remaining_credits=remaining_credits,
                    expiry_date=expiry_text
                )

            await self._save_cookies(page)
            return ScraperResult(
                success=plan is not None,
                credit_plan=plan,
                error="未找到配额信息" if not plan else None
            )

        except Exception as e:
            logger.error(f"抓取配额失败: {e}")
            await self._screenshot_on_error(page, "plan_scrape_error")
            return ScraperResult(success=False, error=str(e))
        finally:
            await page.context.close()

    async def scrape_all(self) -> ScraperResult:
        """一次性抓取用量和配额"""
        usage_result = await self.scrape_usage()
        plan_result = await self.scrape_plan()

        return ScraperResult(
            success=usage_result.success or plan_result.success,
            usage_records=usage_result.usage_records,
            credit_plan=plan_result.credit_plan,
            error=None if (usage_result.success or plan_result.success)
            else f"用量: {usage_result.error}; 配额: {plan_result.error}"
        )

    @staticmethod
    def _parse_number(text: str) -> float:
        """从文本中解析数字，支持K/M后缀"""
        text = text.strip().replace(",", "").replace(" ", "")
        # 移除货币符号
        for ch in ["¥", "$", "€", "%"]:
            text = text.replace(ch, "")
        try:
            if text.upper().endswith("M"):
                return float(text[:-1]) * 1_000_000
            elif text.upper().endswith("K"):
                return float(text[:-1]) * 1_000
            return float(text)
        except ValueError:
            return 0.0
