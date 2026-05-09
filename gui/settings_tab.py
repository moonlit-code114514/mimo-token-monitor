import customtkinter as ctk
import json
from datetime import datetime


class SettingsTab(ctk.CTkFrame):
    """设置标签页：API Key、同步间隔、Credit Plan配置"""

    def __init__(self, master, db, engine, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.db = db
        self.engine = engine
        self._build_ui()

    def _build_ui(self):
        scroll = ctk.CTkScrollableFrame(self, fg_color="transparent")
        scroll.pack(fill="both", expand=True, padx=10, pady=10)

        # ── Credit Plan 配置 ──────────────────────────────
        plan_section = ctk.CTkFrame(scroll, fg_color="#1e1e2e", corner_radius=10)
        plan_section.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(plan_section, text="Credit Plan 配置",
                     font=("Microsoft YaHei", 13, "bold"),
                     text_color="#ffffff").pack(anchor="w", padx=12, pady=(12, 8))

        grid = ctk.CTkFrame(plan_section, fg_color="transparent")
        grid.pack(fill="x", padx=12, pady=(0, 12))

        # 总配额
        ctk.CTkLabel(grid, text="总 Credits:",
                     font=("Microsoft YaHei", 11)).grid(row=0, column=0, sticky="w", pady=4)
        self._total_entry = ctk.CTkEntry(grid, width=200, placeholder_text="例: 1000000")
        self._total_entry.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="w")

        # 到期日
        ctk.CTkLabel(grid, text="到期日期:",
                     font=("Microsoft YaHei", 11)).grid(row=1, column=0, sticky="w", pady=4)
        self._expiry_entry = ctk.CTkEntry(grid, width=200, placeholder_text="YYYY-MM-DD")
        self._expiry_entry.grid(row=1, column=1, padx=(8, 0), pady=4, sticky="w")

        ctk.CTkButton(grid, text="保存配额", width=80,
                      font=("Microsoft YaHei", 11),
                      command=self._save_plan).grid(row=2, column=1, padx=(8, 0),
                                                     pady=8, sticky="w")

        # 加载现有值
        plan = self.db.get_credit_plan()
        if plan:
            if plan["total_credits"] > 0:
                self._total_entry.insert(0, str(int(plan["total_credits"])))
            if plan.get("expiry_date"):
                self._expiry_entry.insert(0, plan["expiry_date"])

        # ── 同步设置 ──────────────────────────────────────
        sync_section = ctk.CTkFrame(scroll, fg_color="#1e1e2e", corner_radius=10)
        sync_section.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(sync_section, text="同步设置",
                     font=("Microsoft YaHei", 13, "bold"),
                     text_color="#ffffff").pack(anchor="w", padx=12, pady=(12, 8))

        sync_grid = ctk.CTkFrame(sync_section, fg_color="transparent")
        sync_grid.pack(fill="x", padx=12, pady=(0, 12))

        ctk.CTkLabel(sync_grid, text="自动同步间隔:",
                     font=("Microsoft YaHei", 11)).grid(row=0, column=0, sticky="w", pady=4)

        self._interval_var = ctk.StringVar(value="5 分钟")
        self._interval_menu = ctk.CTkOptionMenu(
            sync_grid, variable=self._interval_var,
            values=["1 分钟", "5 分钟", "10 分钟", "15 分钟", "30 分钟"],
            width=150
        )
        self._interval_menu.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="w")

        ctk.CTkLabel(sync_grid, text="抓取模式:",
                     font=("Microsoft YaHei", 11)).grid(row=1, column=0, sticky="w", pady=4)

        self._headless_var = ctk.BooleanVar(value=True)
        ctk.CTkCheckBox(sync_grid, text="无头模式（后台运行浏览器）",
                         variable=self._headless_var,
                         font=("Microsoft YaHei", 11)).grid(row=1, column=1,
                                                             padx=(8, 0), pady=4, sticky="w")

        ctk.CTkButton(sync_grid, text="保存设置", width=80,
                      font=("Microsoft YaHei", 11),
                      command=self._save_sync).grid(row=2, column=1, padx=(8, 0),
                                                     pady=8, sticky="w")

        # ── Playwright 登录 ──────────────────────────────
        login_section = ctk.CTkFrame(scroll, fg_color="#1e1e2e", corner_radius=10)
        login_section.pack(fill="x", pady=(0, 10))

        ctk.CTkLabel(login_section, text="MiMo 账号登录",
                     font=("Microsoft YaHei", 13, "bold"),
                     text_color="#ffffff").pack(anchor="w", padx=12, pady=(12, 8))

        ctk.CTkLabel(login_section,
                     text="首次使用需要登录小米账号，后续将使用保存的Cookie自动登录",
                     font=("Microsoft YaHei", 10),
                     text_color="#888888").pack(anchor="w", padx=12)

        login_grid = ctk.CTkFrame(login_section, fg_color="transparent")
        login_grid.pack(fill="x", padx=12, pady=(8, 12))

        ctk.CTkLabel(login_grid, text="手机号:",
                     font=("Microsoft YaHei", 11)).grid(row=0, column=0, sticky="w", pady=4)
        self._phone_entry = ctk.CTkEntry(login_grid, width=200, placeholder_text="手机号")
        self._phone_entry.grid(row=0, column=1, padx=(8, 0), pady=4, sticky="w")

        ctk.CTkLabel(login_grid, text="密码:",
                     font=("Microsoft YaHei", 11)).grid(row=1, column=0, sticky="w", pady=4)
        self._pwd_entry = ctk.CTkEntry(login_grid, width=200, show="*",
                                        placeholder_text="密码")
        self._pwd_entry.grid(row=1, column=1, padx=(8, 0), pady=4, sticky="w")

        ctk.CTkButton(login_grid, text="登录并保存Cookie", width=140,
                      font=("Microsoft YaHei", 11),
                      fg_color="#1e88e5", hover_color="#1565c0",
                      command=self._do_login).grid(row=2, column=1, padx=(8, 0),
                                                     pady=8, sticky="w")

        self._login_status = ctk.CTkLabel(login_grid, text="",
                                           font=("Microsoft YaHei", 10))
        self._login_status.grid(row=3, column=0, columnspan=2, sticky="w", pady=4)

    def _save_plan(self):
        try:
            total = float(self._total_entry.get().strip())
            expiry = self._expiry_entry.get().strip() or None
            self.db.set_credit_plan(total_credits=total, expiry_date=expiry)
            self._show_status("配额已保存", "#4CAF50")
        except ValueError:
            self._show_status("请输入有效的数字", "#f44336")

    def _save_sync(self):
        interval_str = self._interval_var.get()
        minutes = int(interval_str.split()[0])
        self.db.set_setting("sync_interval_minutes", str(minutes))
        self.db.set_setting("headless", str(self._headless_var.get()))
        self.engine._interval = minutes * 60
        self._show_status("同步设置已保存", "#4CAF50")

    def _do_login(self):
        phone = self._phone_entry.get().strip()
        pwd = self._pwd_entry.get().strip()
        if not phone or not pwd:
            self._show_status("请输入手机号和密码", "#f44336")
            return

        self._login_status.configure(text="正在登录...", text_color="#FFC107")
        self.update()

        import threading
        def _login_thread():
            import asyncio
            try:
                loop = asyncio.new_event_loop()
                asyncio.set_event_loop(loop)
                result = loop.run_until_complete(
                    self.engine.scraper.login(phone=phone, password=pwd)
                )
                if result:
                    self.after(0, lambda: self._show_status("登录成功，Cookie已保存", "#4CAF50"))
                else:
                    self.after(0, lambda: self._show_status("登录失败，请检查账号密码", "#f44336"))
            except Exception as e:
                self.after(0, lambda: self._show_status(f"登录异常: {e}", "#f44336"))

        threading.Thread(target=_login_thread, daemon=True).start()

    def _show_status(self, text, color="#888888"):
        self._login_status.configure(text=text, text_color=color)

    def refresh(self):
        pass
