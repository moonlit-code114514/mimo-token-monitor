import customtkinter as ctk
from gui.dashboard_tab import DashboardTab
from gui.statistics_tab import StatisticsTab
from gui.alerts_tab import AlertsTab
from gui.settings_tab import SettingsTab


class MainWindow(ctk.CTkToplevel):
    """详细统计主窗口：侧边栏导航 + 多标签页"""

    def __init__(self, master, db, engine, **kwargs):
        super().__init__(master, **kwargs)
        self.db = db
        self.engine = engine

        self.title("MiMo Token Monitor - 详细统计")
        self.geometry("860x540")
        self.minsize(800, 500)

        self._current_tab = None
        self._tabs = {}

        self._build_ui()
        self.protocol("WM_DELETE_WINDOW", self._on_close)
        self.withdraw()  # 默认隐藏

    def _build_ui(self):
        # 侧边栏
        self._sidebar = ctk.CTkFrame(self, fg_color="#16213e", width=140, corner_radius=0)
        self._sidebar.pack(side="left", fill="y")
        self._sidebar.pack_propagate(False)

        # Logo
        ctk.CTkLabel(self._sidebar, text="MiMo",
                     font=("Microsoft YaHei", 16, "bold"),
                     text_color="#4FC3F7").pack(pady=(20, 4))
        ctk.CTkLabel(self._sidebar, text="Token Monitor",
                     font=("Microsoft YaHei", 10),
                     text_color="#888888").pack(pady=(0, 20))

        # 导航按钮
        nav_items = [
            ("Dashboard", "dashboard"),
            ("统计详情", "statistics"),
            ("告警记录", "alerts"),
            ("设置", "settings"),
        ]

        self._nav_buttons = {}
        for text, key in nav_items:
            btn = ctk.CTkButton(
                self._sidebar, text=text, width=120, height=36,
                font=("Microsoft YaHei", 12),
                fg_color="transparent",
                hover_color="#1a2744",
                anchor="w",
                command=lambda k=key: self._switch_tab(k)
            )
            btn.pack(padx=10, pady=2)
            self._nav_buttons[key] = btn

        # 版本号
        ctk.CTkLabel(self._sidebar, text="v0.1.0",
                     font=("Microsoft YaHei", 9),
                     text_color="#444444").pack(side="bottom", pady=10)

        # 内容区
        self._content = ctk.CTkFrame(self, fg_color="#1a1a2e", corner_radius=0)
        self._content.pack(side="right", fill="both", expand=True)

        # 创建各个标签页
        self._tabs["dashboard"] = DashboardTab(self._content, self.db)
        self._tabs["statistics"] = StatisticsTab(self._content, self.db)
        self._tabs["alerts"] = AlertsTab(self._content, self.db)
        self._tabs["settings"] = SettingsTab(self._content, self.db, self.engine)

        # 默认显示Dashboard
        self._switch_tab("dashboard")

    def _switch_tab(self, key: str):
        # 隐藏当前标签页
        if self._current_tab:
            self._tabs[self._current_tab].pack_forget()
            self._nav_buttons[self._current_tab].configure(fg_color="transparent")

        # 显示新标签页
        self._tabs[key].pack(fill="both", expand=True)
        self._nav_buttons[key].configure(fg_color="#1a2744")
        self._current_tab = key

        # 刷新数据
        self._tabs[key].refresh()

    def show(self, tab: str = None):
        """显示主窗口，可指定默认标签页"""
        self.deiconify()
        self.lift()
        self.focus_force()
        if tab and tab in self._tabs:
            self._switch_tab(tab)
        else:
            # 刷新当前标签页
            if self._current_tab:
                self._tabs[self._current_tab].refresh()

    def _on_close(self):
        self.withdraw()

    def refresh(self):
        """刷新当前标签页"""
        if self._current_tab and self._current_tab in self._tabs:
            self._tabs[self._current_tab].refresh()
