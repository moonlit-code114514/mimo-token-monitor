import customtkinter as ctk


class CreditCard(ctk.CTkFrame):
    """数据卡片组件：标题 + 大数字 + 副标题"""

    def __init__(self, master, title: str, value: str = "0",
                 subtitle: str = "", width=140, height=80, **kwargs):
        super().__init__(master, width=width, height=height,
                         fg_color="#1e1e2e", corner_radius=12, **kwargs)

        self.grid_propagate(False)

        self._title_label = ctk.CTkLabel(
            self, text=title,
            font=("Microsoft YaHei", 11),
            text_color="#888888"
        )
        self._title_label.grid(row=0, column=0, padx=12, pady=(8, 0), sticky="w")

        self._value_label = ctk.CTkLabel(
            self, text=value,
            font=("Microsoft YaHei", 20, "bold"),
            text_color="#ffffff"
        )
        self._value_label.grid(row=1, column=0, padx=12, pady=(2, 0), sticky="w")

        self._subtitle_label = ctk.CTkLabel(
            self, text=subtitle,
            font=("Microsoft YaHei", 10),
            text_color="#666666"
        )
        self._subtitle_label.grid(row=2, column=0, padx=12, pady=(0, 8), sticky="w")

    def update_value(self, value: str, subtitle: str = None):
        self._value_label.configure(text=value)
        if subtitle is not None:
            self._subtitle_label.configure(text=subtitle)
