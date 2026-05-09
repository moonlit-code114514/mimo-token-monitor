import customtkinter as ctk
import json


class AlertsTab(ctk.CTkFrame):
    """告警标签页：规则管理 + 告警历史"""

    def __init__(self, master, db, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.db = db
        self._build_ui()

    def _build_ui(self):
        # 告警规则区域
        rules_frame = ctk.CTkFrame(self, fg_color="#1e1e2e", corner_radius=10)
        rules_frame.pack(fill="x", padx=10, pady=(10, 5))

        header = ctk.CTkFrame(rules_frame, fg_color="transparent")
        header.pack(fill="x", padx=10, pady=(10, 5))

        ctk.CTkLabel(header, text="告警规则",
                     font=("Microsoft YaHei", 13, "bold"),
                     text_color="#ffffff").pack(side="left")

        self._rules_scroll = ctk.CTkScrollableFrame(rules_frame, fg_color="transparent",
                                                      height=160)
        self._rules_scroll.pack(fill="x", padx=10, pady=(0, 10))

        # 告警历史
        history_frame = ctk.CTkFrame(self, fg_color="#1e1e2e", corner_radius=10)
        history_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        ctk.CTkLabel(history_frame, text="告警历史",
                     font=("Microsoft YaHei", 13, "bold"),
                     text_color="#ffffff").pack(anchor="w", padx=10, pady=(10, 5))

        self._history_scroll = ctk.CTkScrollableFrame(history_frame, fg_color="transparent")
        self._history_scroll.pack(fill="both", expand=True, padx=10, pady=(0, 10))

    def refresh(self):
        self._update_rules()
        self._update_history()

    def _update_rules(self):
        for w in self._rules_scroll.winfo_children():
            w.destroy()

        rules = self.db.get_alert_rules(enabled_only=False)
        for rule in rules:
            row = ctk.CTkFrame(self._rules_scroll, fg_color="#16213e", height=32)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)

            # 启用开关
            enabled_var = ctk.BooleanVar(value=bool(rule["enabled"]))
            cb = ctk.CTkCheckBox(row, text="", width=20,
                                  variable=enabled_var,
                                  command=lambda r=rule, v=enabled_var: self._toggle_rule(r, v))
            cb.pack(side="left", padx=(8, 4))

            # 规则名
            severity_icon = "!!" if rule["severity"] == "critical" else "!"
            ctk.CTkLabel(row, text=f"[{severity_icon}] {rule['name']}",
                         font=("Microsoft YaHei", 10),
                         text_color="#cccccc",
                         anchor="w").pack(side="left", padx=4, fill="x", expand=True)

            # 阈值描述
            desc = self._rule_description(rule)
            ctk.CTkLabel(row, text=desc,
                         font=("Microsoft YaHei", 9),
                         text_color="#888888").pack(side="left", padx=4)

            # 冷却时间
            ctk.CTkLabel(row, text=f"冷却{rule['cooldown_minutes']}分钟",
                         font=("Microsoft YaHei", 9),
                         text_color="#666666").pack(side="left", padx=4)

    def _rule_description(self, rule: dict) -> str:
        rt = rule["rule_type"]
        th = rule["threshold"]
        if rt == "remaining_pct":
            return f"剩余 < {th}%"
        elif rt == "daily_surge":
            return f"日增 > {th}%"
        elif rt == "expiry_days":
            return f"过期 < {th}天"
        return rt

    def _toggle_rule(self, rule, var):
        self.db.update_alert_rule(rule["id"], enabled=1 if var.get() else 0)

    def _update_history(self):
        for w in self._history_scroll.winfo_children():
            w.destroy()

        history = self.db.get_alert_history(limit=50)
        if not history:
            ctk.CTkLabel(self._history_scroll, text="暂无告警记录",
                         font=("Microsoft YaHei", 11),
                         text_color="#666666").pack(pady=20)
            return

        for h in history:
            row = ctk.CTkFrame(self._history_scroll, fg_color="#16213e", height=28)
            row.pack(fill="x", pady=1)
            row.pack_propagate(False)

            icon = "!!" if h["severity"] == "critical" else "!"
            color = "#f44336" if h["severity"] == "critical" else "#FF9800"

            ctk.CTkLabel(row, text=f"[{icon}]",
                         font=("Microsoft YaHei", 10, "bold"),
                         text_color=color).pack(side="left", padx=(8, 4))

            ctk.CTkLabel(row, text=h["triggered_at"],
                         font=("Microsoft YaHei", 9),
                         text_color="#888888").pack(side="left", padx=4)

            ctk.CTkLabel(row, text=h["message"],
                         font=("Microsoft YaHei", 10),
                         text_color="#cccccc",
                         anchor="w").pack(side="left", padx=4, fill="x", expand=True)
