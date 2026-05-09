import customtkinter as ctk


class ProgressBar(ctk.CTkFrame):
    """自定义圆角进度条"""

    def __init__(self, master, width=200, height=16, fg_color="#2b2b2b",
                 progress_color="#4CAF50", corner_radius=8, **kwargs):
        super().__init__(master, width=width, height=height,
                         fg_color=fg_color, corner_radius=corner_radius, **kwargs)
        self._progress_color = progress_color
        self._value = 0.0  # 0-100
        self._bar = ctk.CTkFrame(self, fg_color=progress_color,
                                  corner_radius=corner_radius)
        self._label = ctk.CTkLabel(self, text="0%", font=("Microsoft YaHei", 10),
                                    text_color="white")
        self._label.place(relx=0.5, rely=0.5, anchor="center")
        self._update_bar()

    def set_value(self, value: float):
        self._value = max(0, min(100, value))
        # 根据值变色
        if self._value < 10:
            self._progress_color = "#f44336"  # 红
        elif self._value < 20:
            self._progress_color = "#FF9800"  # 橙
        elif self._value < 50:
            self._progress_color = "#FFC107"  # 黄
        else:
            self._progress_color = "#4CAF50"  # 绿
        self._bar.configure(fg_color=self._progress_color)
        self._label.configure(text=f"{self._value:.1f}%")
        self._update_bar()

    def _update_bar(self):
        bar_width = max(1, self.winfo_width() * self._value / 100)
        self._bar.place(x=0, y=0, relheight=1.0, width=bar_width)
