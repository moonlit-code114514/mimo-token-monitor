import customtkinter as ctk
from gui.components.chart_widget import ChartWidget
from core.credit_calculator import format_tokens, format_credits
from datetime import datetime


class DashboardTab(ctk.CTkFrame):
    """Dashboard标签页：趋势图 + 饼图 + 告警历史"""

    def __init__(self, master, db, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.db = db
        self._build_ui()

    def _build_ui(self):
        # 顶部统计卡片
        cards_frame = ctk.CTkFrame(self, fg_color="transparent")
        cards_frame.pack(fill="x", padx=10, pady=(10, 5))

        self._today_card = self._make_card(cards_frame, "今日消耗", "0 tok", "--请求")
        self._today_card.pack(side="left", padx=(0, 8), fill="x", expand=True)

        self._total_card = self._make_card(cards_frame, "总配额", "--", "--")
        self._total_card.pack(side="left", padx=4, fill="x", expand=True)

        self._remaining_card = self._make_card(cards_frame, "剩余", "--", "0%")
        self._remaining_card.pack(side="left", padx=(8, 0), fill="x", expand=True)

        # 图表区域
        charts_frame = ctk.CTkFrame(self, fg_color="transparent")
        charts_frame.pack(fill="both", expand=True, padx=10, pady=5)

        # 7日趋势图
        left_chart = ctk.CTkFrame(charts_frame, fg_color="#1e1e2e", corner_radius=10)
        left_chart.pack(side="left", fill="both", expand=True, padx=(0, 5))

        ctk.CTkLabel(left_chart, text="7日Credit消耗趋势",
                     font=("Microsoft YaHei", 11),
                     text_color="#aaaaaa").pack(pady=(8, 0))

        self._trend_chart = ChartWidget(left_chart, width=5, height=2.8)
        self._trend_chart.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        # 模型分布饼图
        right_chart = ctk.CTkFrame(charts_frame, fg_color="#1e1e2e", corner_radius=10,
                                    width=240)
        right_chart.pack(side="right", fill="y", padx=(5, 0))
        right_chart.pack_propagate(False)

        ctk.CTkLabel(right_chart, text="今日模型分布",
                     font=("Microsoft YaHei", 11),
                     text_color="#aaaaaa").pack(pady=(8, 0))

        self._pie_chart = ChartWidget(right_chart, width=3, height=2.8)
        self._pie_chart.pack(fill="both", expand=True, padx=8, pady=(4, 8))

        # 告警历史
        alert_frame = ctk.CTkFrame(self, fg_color="#1e1e2e", corner_radius=10)
        alert_frame.pack(fill="x", padx=10, pady=(5, 10))

        ctk.CTkLabel(alert_frame, text="最近告警",
                     font=("Microsoft YaHei", 11),
                     text_color="#aaaaaa").pack(anchor="w", padx=10, pady=(8, 4))

        self._alert_text = ctk.CTkTextbox(alert_frame, height=60,
                                           fg_color="#16213e",
                                           font=("Microsoft YaHei", 10),
                                           text_color="#cccccc",
                                           state="disabled")
        self._alert_text.pack(fill="x", padx=10, pady=(0, 8))

    def _make_card(self, parent, title, value, subtitle):
        frame = ctk.CTkFrame(parent, fg_color="#1e1e2e", corner_radius=10, height=65)
        frame.pack_propagate(False)

        ctk.CTkLabel(frame, text=title,
                     font=("Microsoft YaHei", 10),
                     text_color="#888888").pack(anchor="w", padx=10, pady=(8, 0))

        val_label = ctk.CTkLabel(frame, text=value,
                                  font=("Microsoft YaHei", 18, "bold"),
                                  text_color="#ffffff")
        val_label.pack(anchor="w", padx=10)

        sub_label = ctk.CTkLabel(frame, text=subtitle,
                                  font=("Microsoft YaHei", 9),
                                  text_color="#666666")
        sub_label.pack(anchor="w", padx=10, pady=(0, 6))

        frame._value_label = val_label
        frame._sub_label = sub_label
        return frame

    def refresh(self):
        """刷新所有数据和图表"""
        self._update_cards()
        self._update_trend_chart()
        self._update_pie_chart()
        self._update_alerts()

    def _update_cards(self):
        today = self.db.get_today_usage()
        plan = self.db.get_credit_plan()

        # 今日消耗
        self._today_card._value_label.configure(
            text=format_tokens(today.get("total_tokens", 0)) + " tok"
        )
        self._today_card._sub_label.configure(
            text=f"{today.get('request_count', 0)} 次请求"
        )

        # 总配额
        total = plan["total_credits"] if plan else 0
        self._total_card._value_label.configure(
            text=format_credits(total) if total > 0 else "--"
        )
        expiry = plan["expiry_date"] if plan else None
        self._total_card._sub_label.configure(
            text=f"到期: {expiry}" if expiry else "未设置到期日"
        )

        # 剩余
        remaining = plan["remaining_credits"] if plan else 0
        pct = (remaining / total * 100) if total > 0 else 0
        self._remaining_card._value_label.configure(
            text=format_credits(remaining) if total > 0 else "--"
        )
        self._remaining_card._sub_label.configure(text=f"{pct:.1f}%")

    def _update_trend_chart(self):
        self._trend_chart.clear()
        data = self.db.get_last_7days_summary()
        if data:
            dates = [d["date"][-5:] for d in reversed(data)]  # MM-DD
            credits = [d["total_credits"] for d in reversed(data)]
            self._trend_chart.plot_bar(dates, credits, color="#4FC3F7")
            self._trend_chart.ax.set_ylabel("Credits", fontsize=8, color="#888888")
        else:
            self._trend_chart.ax.text(0.5, 0.5, "暂无数据", ha="center", va="center",
                                       color="#888888", fontsize=10,
                                       transform=self._trend_chart.ax.transAxes)
        self._trend_chart.draw()

    def _update_pie_chart(self):
        self._pie_chart.clear()
        breakdown = self.db.get_today_model_breakdown()
        if breakdown:
            labels = [b["model"].replace("mimo-", "").replace("MiMo-", "")
                      for b in breakdown]
            values = [b["total_credits"] for b in breakdown]
            self._pie_chart.plot_pie(labels, values)
        else:
            self._pie_chart.ax.text(0.5, 0.5, "暂无数据", ha="center", va="center",
                                     color="#888888", fontsize=10,
                                     transform=self._pie_chart.ax.transAxes)
        self._pie_chart.draw()

    def _update_alerts(self):
        history = self.db.get_alert_history(limit=10)
        self._alert_text.configure(state="normal")
        self._alert_text.delete("1.0", "end")
        if history:
            for h in history:
                icon = "!!" if h["severity"] == "critical" else "!"
                line = f"[{icon}] {h['triggered_at']}  {h['message']}\n"
                self._alert_text.insert("end", line)
        else:
            self._alert_text.insert("end", "暂无告警记录\n")
        self._alert_text.configure(state="disabled")
