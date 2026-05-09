import logging
import threading
import time
from datetime import datetime
from pathlib import Path

import yaml

from db.database import Database
from core.scraper import MiMoScraper
from core.alert_engine import AlertEngine
from core.credit_calculator import calculate_credit_cost, format_tokens, format_credits

logger = logging.getLogger(__name__)

CONFIG_PATH = Path(__file__).parent.parent / "config.yaml"


class Engine:
    """主引擎：协调抓取器、数据库、告警引擎和GUI"""

    def __init__(self, db: Database):
        self.db = db
        self.config = self._load_config()
        self.scraper = MiMoScraper(
            headless=self.config.get("scraper", {}).get("headless", True),
            timeout=self.config.get("scraper", {}).get("timeout_seconds", 30) * 1000,
        )
        self.alert_engine = AlertEngine(db, self.config.get("alerts", {}))
        self._timer = None
        self._running = False
        self._interval = self.config.get("scraper", {}).get("interval_minutes", 5) * 60
        self._on_update_callbacks = []
        self._scraper_initialized = False

    def _load_config(self) -> dict:
        if CONFIG_PATH.exists():
            with open(CONFIG_PATH, "r", encoding="utf-8") as f:
                return yaml.safe_load(f) or {}
        return {}

    def register_callback(self, callback):
        """注册数据更新回调，每次同步完成后调用"""
        self._on_update_callbacks.append(callback)

    def _notify_update(self, data: dict):
        for cb in self._on_update_callbacks:
            try:
                cb(data)
            except Exception as e:
                logger.warning(f"回调执行失败: {e}")

    def start(self):
        """启动定时同步"""
        if self._running:
            return
        self._running = True
        # 初始化默认告警规则
        default_rules = self.config.get("alerts", {}).get("default_rules", [])
        if default_rules:
            self.db.seed_default_rules(default_rules)
        logger.info(f"引擎启动，同步间隔 {self._interval // 60} 分钟")
        self._schedule_next()

    def stop(self):
        """停止定时同步"""
        self._running = False
        if self._timer:
            self._timer.cancel()
            self._timer = None
        logger.info("引擎已停止")

    def _schedule_next(self):
        if not self._running:
            return
        self._timer = threading.Timer(self._interval, self._tick)
        self._timer.daemon = True
        self._timer.start()

    def _tick(self):
        """定时触发的同步任务"""
        if not self._running:
            return
        try:
            self.sync_once()
        except Exception as e:
            logger.error(f"同步异常: {e}")
        finally:
            self._schedule_next()

    def sync_once(self) -> dict:
        """执行一次同步（可在外部手动触发）"""
        logger.info("开始同步...")
        result = {
            "success": False,
            "timestamp": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "today_tokens": 0,
            "today_credits": 0.0,
            "remaining_pct": 0.0,
            "records_count": 0,
            "alerts": [],
            "error": None,
        }

        try:
            # 初始化scraper
            if not self._scraper_initialized:
                self._init_scraper()

            # 抓取数据
            scrape_result = self._run_async(self.scraper.scrape_all())

            if scrape_result.success:
                # 存储用量记录
                for record in scrape_result.usage_records:
                    self.db.insert_usage(
                        model=record.model,
                        prompt_tokens=record.prompt_tokens,
                        completion_tokens=record.completion_tokens,
                        total_tokens=record.total_tokens,
                        credit_cost=record.credit_cost,
                        source=record.source,
                    )
                result["records_count"] = len(scrape_result.usage_records)

                # 更新配额
                if scrape_result.credit_plan:
                    plan = scrape_result.credit_plan
                    self.db.set_credit_plan(
                        total_credits=plan.total_credits,
                        used_credits=plan.used_credits,
                        remaining_credits=plan.remaining_credits,
                        expiry_date=plan.expiry_date,
                    )
                else:
                    # 用本地数据更新已用credits
                    self.db.update_credit_plan_used()

                result["success"] = True
            else:
                result["error"] = scrape_result.error
                logger.warning(f"抓取失败: {scrape_result.error}")

            # 获取今日汇总
            today = self.db.get_today_usage()
            result["today_tokens"] = today.get("total_tokens", 0)
            result["today_credits"] = today.get("total_credits", 0.0)

            # 获取剩余百分比
            plan = self.db.get_credit_plan()
            if plan and plan["total_credits"] > 0:
                result["remaining_pct"] = plan["remaining_credits"] / plan["total_credits"] * 100

            # 检查告警
            alerts = self.alert_engine.check_all()
            result["alerts"] = alerts

            self._notify_update(result)
            logger.info(f"同步完成: 今日 {format_tokens(result['today_tokens'])} tokens, "
                        f"剩余 {result['remaining_pct']:.1f}%")

        except Exception as e:
            result["error"] = str(e)
            logger.error(f"同步异常: {e}", exc_info=True)

        return result

    def _init_scraper(self):
        """初始化Playwright（需在子线程中运行）"""
        async def _init():
            await self.scraper.start()
        self._run_async(_init())
        self._scraper_initialized = True

    def _run_async(self, coro):
        """在新事件循环中运行异步代码"""
        import asyncio
        try:
            loop = asyncio.get_event_loop()
            if loop.is_running():
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        try:
            return loop.run_until_complete(coro)
        finally:
            pass  # 不关闭，留给下次用

    def get_widget_data(self) -> dict:
        """获取widget展示所需的汇总数据"""
        today = self.db.get_today_usage()
        plan = self.db.get_credit_plan()
        breakdown = self.db.get_today_model_breakdown()

        remaining_pct = 0.0
        total_credits = 0.0
        remaining_credits = 0.0
        expiry_date = None
        days_left = None

        if plan:
            total_credits = plan["total_credits"]
            remaining_credits = plan["remaining_credits"]
            expiry_date = plan["expiry_date"]
            if total_credits > 0:
                remaining_pct = remaining_credits / total_credits * 100
            if expiry_date:
                try:
                    exp = datetime.strptime(expiry_date, "%Y-%m-%d")
                    days_left = (exp - datetime.now()).days
                except ValueError:
                    pass

        last_sync = self.db.get_setting("last_sync_time", "从未同步")

        return {
            "today_tokens": today.get("total_tokens", 0),
            "today_credits": today.get("total_credits", 0.0),
            "today_requests": today.get("request_count", 0),
            "total_credits": total_credits,
            "remaining_credits": remaining_credits,
            "remaining_pct": remaining_pct,
            "expiry_date": expiry_date,
            "days_left": days_left,
            "model_breakdown": breakdown,
            "last_sync": last_sync,
        }

    def cleanup(self):
        """清理资源"""
        self.stop()
        try:
            self._run_async(self.scraper.stop())
        except Exception:
            pass
