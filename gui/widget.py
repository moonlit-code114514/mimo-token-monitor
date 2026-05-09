import customtkinter as ctk
import ctypes
import ctypes.wintypes
from core.credit_calculator import format_tokens, format_credits


class FloatingWidget(ctk.CTkToplevel):
    """桌面悬浮小组件：320×200px 置顶半透明窗口"""

    def __init__(self, master, engine, on_sync=None, on_open_main=None, **kwargs):
        super().__init__(master, **kwargs)
        self.engine = engine
        self._on_sync = on_sync
        self._on_open_main = on_open_main
        self._drag_data = {"x": 0, "y": 0}

        self.title("MiMo Token Monitor")
        self.geometry("320x200")
        self.resizable(False, False)
        self.overrideredirect(True)  # 无边框

        # 置顶 + 半透明
        self.wm_attributes("-topmost", True)
        self.wm_attributes("-alpha", 0.92)

        # Windows圆角
        self._set_rounded_corners()

        # 初始位置：屏幕右上角
        screen_w = self.winfo_screenwidth()
        self.geometry(f"320x200+{screen_w - 340}+30")

        self._build_ui()
        self._bind_drag()

    def _set_rounded_corners(self):
        """Windows API 设置圆角窗口"""
        try:
            hwnd = ctypes.windll.user32.GetParent(self.winfo_id())
            # DWMWA_WINDOW_CORNER_PREFERENCE = 33
            # DWMWCP_ROUND = 2
            ctypes.windll.dwmapi.DwmSetWindowAttribute(
                hwnd, 33, ctypes.byref(ctypes.c_int(2)), ctypes.sizeof(ctypes.c_int)
            )
        except Exception:
            pass  # 非Windows或不支持时忽略

    def _build_ui(self):
        # 主容器
        self.container = ctk.CTkFrame(self, fg_color="#1a1a2e", corner_radius=16)
        self.container.pack(fill="both", expand=True, padx=0, pady=0)

        # 标题栏 (保存为实例变量供拖拽绑定)
        self._title_bar = ctk.CTkFrame(self.container, fg_color="transparent", height=28)
        self._title_bar.pack(fill="x", padx=10, pady=(6, 0))
        self._title_bar.pack_propagate(False)

        self._title_label = ctk.CTkLabel(self._title_bar, text="MiMo Token Monitor",
                                          font=("Microsoft YaHei", 11, "bold"),
                                          text_color="#e0e0e0")
        self._title_label.pack(side="left")

        # 关闭按钮
        self._close_btn = ctk.CTkButton(
            self._title_bar, text="x", width=24, height=24,
            fg_color="transparent", hover_color="#e53935",
            font=("Arial", 12), text_color="#888888",
            command=self._hide
        )
        self._close_btn.pack(side="right", padx=(0, 0))

        # 钉住按钮
        self._pinned = True
        self._pin_btn = ctk.CTkButton(
            self._title_bar, text="*", width=24, height=24,
            fg_color="transparent", hover_color="#333333",
            font=("Arial", 12), text_color="#FFD700",
            command=self._toggle_pin
        )
        self._pin_btn.pack(side="right", padx=(0, 4))

        # 数据区域
        self._data_frame = ctk.CTkFrame(self.container, fg_color="transparent")
        self._data_frame.pack(fill="x", padx=10, pady=(4, 0))

        # 左侧：今日消耗
        self._left_card = ctk.CTkFrame(self._data_frame, fg_color="#16213e",
                                        corner_radius=10, width=140, height=72)
        self._left_card.pack(side="left", padx=(0, 5))
        self._left_card.pack_propagate(False)

        ctk.CTkLabel(self._left_card, text="今日消耗",
                     font=("Microsoft YaHei", 10),
                     text_color="#888888").pack(anchor="w", padx=8, pady=(6, 0))

        self._today_tokens_label = ctk.CTkLabel(
            self._left_card, text="0 tok",
            font=("Microsoft YaHei", 16, "bold"),
            text_color="#4FC3F7"
        )
        self._today_tokens_label.pack(anchor="w", padx=8)

        # 右侧：剩余配额
        self._right_card = ctk.CTkFrame(self._data_frame, fg_color="#16213e",
                                         corner_radius=10, width=150, height=72)
        self._right_card.pack(side="right", padx=(5, 0))
        self._right_card.pack_propagate(False)

        ctk.CTkLabel(self._right_card, text="剩余配额",
                     font=("Microsoft YaHei", 10),
                     text_color="#888888").pack(anchor="w", padx=8, pady=(6, 0))

        self._remaining_label = ctk.CTkLabel(
            self._right_card, text="-- / --",
            font=("Microsoft YaHei", 13, "bold"),
            text_color="#81C784"
        )
        self._remaining_label.pack(anchor="w", padx=8)

        # 进度条
        self._progress_frame = ctk.CTkFrame(self.container, fg_color="transparent", height=18)
        self._progress_frame.pack(fill="x", padx=10, pady=(4, 0))
        self._progress_frame.pack_propagate(False)

        self._progress_bg = ctk.CTkFrame(self._progress_frame, fg_color="#2b2b2b",
                                          corner_radius=9, height=18)
        self._progress_bg.pack(fill="x")

        self._progress_bar = ctk.CTkFrame(self._progress_bg, fg_color="#4CAF50",
                                           corner_radius=9, height=18)
        self._progress_pct_label = ctk.CTkLabel(
            self._progress_bg, text="0%",
            font=("Microsoft YaHei", 9), text_color="white"
        )
        self._progress_pct_label.place(relx=0.5, rely=0.5, anchor="center")

        # 模型分布 + 底部栏
        self._bottom_frame = ctk.CTkFrame(self.container, fg_color="transparent", height=28)
        self._bottom_frame.pack(fill="x", padx=10, pady=(4, 6))
        self._bottom_frame.pack_propagate(False)

        self._model_label = ctk.CTkLabel(
            self._bottom_frame, text="暂无数据",
            font=("Microsoft YaHei", 9), text_color="#666666"
        )
        self._model_label.pack(side="left")

        self._sync_label = ctk.CTkLabel(
            self._bottom_frame, text="上次同步: --",
            font=("Microsoft YaHei", 9), text_color="#555555"
        )
        self._sync_label.pack(side="left", padx=(10, 0))

        self._sync_btn = ctk.CTkButton(
            self._bottom_frame, text="同步", width=45, height=22,
            font=("Microsoft YaHei", 9),
            fg_color="#1e88e5", hover_color="#1565c0",
            corner_radius=6,
            command=self._do_sync
        )
        self._sync_btn.pack(side="right")

        # 双击打开主窗口
        self.container.bind("<Double-Button-1>", lambda e: self._open_main())

    def _bind_drag(self):
        """标题栏专用拖拽区 + 空白区域拖拽"""
        # 绑定到标题栏标签（标题文字区域可拖拽）
        self._title_label.bind("<Button-1>", self._start_drag)
        self._title_label.bind("<B1-Motion>", self._do_drag)
        self._title_label.bind("<ButtonRelease-1>", self._stop_drag)

        # 绑定到标题栏frame的空白区域
        self._title_bar.bind("<Button-1>", self._start_drag)
        self._title_bar.bind("<B1-Motion>", self._do_drag)
        self._title_bar.bind("<ButtonRelease-1>", self._stop_drag)

        # 绑定到数据区域和底部区域（非按钮区）
        for widget in [self.container, self._data_frame,
                       self._left_card, self._right_card,
                       self._progress_frame, self._progress_bg,
                       self._bottom_frame,
                       self._today_tokens_label, self._remaining_label,
                       self._model_label, self._sync_label,
                       self._progress_pct_label]:
            widget.bind("<Button-1>", self._start_drag)
            widget.bind("<B1-Motion>", self._do_drag)
            widget.bind("<ButtonRelease-1>", self._stop_drag)

    def _start_drag(self, event):
        self._drag_data["x"] = event.x_root
        self._drag_data["y"] = event.y_root

    def _do_drag(self, event):
        dx = event.x_root - self._drag_data["x"]
        dy = event.y_root - self._drag_data["y"]
        self.geometry(f"+{self.winfo_x() + dx}+{self.winfo_y() + dy}")
        self._drag_data["x"] = event.x_root
        self._drag_data["y"] = event.y_root

    def _stop_drag(self, event):
        self._drag_data["x"] = 0
        self._drag_data["y"] = 0

    def _toggle_pin(self):
        self._pinned = not self._pinned
        self.wm_attributes("-topmost", self._pinned)
        self._pin_btn.configure(
            text_color="#FFD700" if self._pinned else "#555555"
        )

    def _hide(self):
        self.withdraw()

    def show(self):
        self.deiconify()
        self.lift()

    def _do_sync(self):
        self._sync_btn.configure(text="...", state="disabled")
        if self._on_sync:
            self._on_sync()
        self.after(2000, lambda: self._sync_btn.configure(text="同步", state="normal"))

    def _open_main(self):
        if self._on_open_main:
            self._on_open_main()

    def update_data(self, data: dict):
        """更新widget显示数据"""
        # 今日消耗
        today_tok = data.get("today_tokens", 0)
        self._today_tokens_label.configure(text=format_tokens(today_tok) + " tok")

        # 剩余配额
        total = data.get("total_credits", 0)
        remaining = data.get("remaining_credits", 0)
        if total > 0:
            self._remaining_label.configure(
                text=f"{format_credits(remaining)} / {format_credits(total)}"
            )
        else:
            self._remaining_label.configure(text="未配置配额")

        # 进度条
        pct = data.get("remaining_pct", 0)
        bar_width = max(0, min(1.0, pct / 100))
        self._progress_bar.place(relx=0, rely=0, relheight=1.0, relwidth=bar_width)
        self._progress_pct_label.configure(text=f"{pct:.1f}%")
        # 颜色
        if pct < 10:
            color = "#f44336"
        elif pct < 20:
            color = "#FF9800"
        elif pct < 50:
            color = "#FFC107"
        else:
            color = "#4CAF50"
        self._progress_bar.configure(fg_color=color)

        # 模型分布
        breakdown = data.get("model_breakdown", [])
        if breakdown:
            parts = []
            for b in breakdown[:3]:
                model_short = b["model"].replace("mimo-", "").replace("MiMo-", "")
                parts.append(f"{model_short}: {format_tokens(b['total_tokens'])}")
            self._model_label.configure(text="  ".join(parts))
        else:
            self._model_label.configure(text="暂无数据")

        # 上次同步
        last_sync = data.get("last_sync", "从未同步")
        self._sync_label.configure(text=f"同步: {last_sync[-8:] if len(last_sync) > 8 else last_sync}")
