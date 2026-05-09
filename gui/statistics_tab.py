import customtkinter as ctk
import csv
from datetime import datetime, timedelta
from tkinter import filedialog
from core.credit_calculator import format_tokens, format_credits


class StatisticsTab(ctk.CTkFrame):
    """统计详情标签页：用量表格 + 日期筛选 + CSV导出"""

    def __init__(self, master, db, **kwargs):
        super().__init__(master, fg_color="transparent", **kwargs)
        self.db = db
        self._build_ui()

    def _build_ui(self):
        # 顶部筛选栏
        filter_frame = ctk.CTkFrame(self, fg_color="transparent")
        filter_frame.pack(fill="x", padx=10, pady=(10, 5))

        ctk.CTkLabel(filter_frame, text="起始:",
                     font=("Microsoft YaHei", 11)).pack(side="left")

        self._start_entry = ctk.CTkEntry(filter_frame, width=120,
                                          placeholder_text="YYYY-MM-DD")
        self._start_entry.pack(side="left", padx=(4, 10))
        self._start_entry.insert(0, (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d"))

        ctk.CTkLabel(filter_frame, text="结束:",
                     font=("Microsoft YaHei", 11)).pack(side="left")

        self._end_entry = ctk.CTkEntry(filter_frame, width=120,
                                        placeholder_text="YYYY-MM-DD")
        self._end_entry.pack(side="left", padx=(4, 10))
        self._end_entry.insert(0, datetime.now().strftime("%Y-%m-%d"))

        ctk.CTkButton(filter_frame, text="查询", width=60,
                      font=("Microsoft YaHei", 11),
                      command=self._query).pack(side="left", padx=4)

        ctk.CTkButton(filter_frame, text="导出CSV", width=80,
                      font=("Microsoft YaHei", 11),
                      fg_color="#4CAF50", hover_color="#388E3C",
                      command=self._export_csv).pack(side="right")

        # 表格
        table_frame = ctk.CTkFrame(self, fg_color="#1e1e2e", corner_radius=10)
        table_frame.pack(fill="both", expand=True, padx=10, pady=(5, 10))

        # 表头
        header = ctk.CTkFrame(table_frame, fg_color="#16213e", height=30)
        header.pack(fill="x")
        header.pack_propagate(False)

        headers = [("日期", 100), ("Prompt Tokens", 120), ("Completion Tokens", 120),
                    ("Total Tokens", 110), ("Credits", 90), ("请求数", 70)]
        for text, width in headers:
            ctk.CTkLabel(header, text=text, width=width,
                         font=("Microsoft YaHei", 10, "bold"),
                         text_color="#aaaaaa").pack(side="left", padx=2)

        # 数据区域
        self._scroll_frame = ctk.CTkScrollableFrame(table_frame, fg_color="transparent")
        self._scroll_frame.pack(fill="both", expand=True)

        self._data = []

    def _query(self):
        start = self._start_entry.get().strip()
        end = self._end_entry.get().strip()
        if not start or not end:
            return

        self._data = self.db.get_daily_summary_range(start, end)
        self._update_table()

    def _update_table(self):
        # 清空
        for w in self._scroll_frame.winfo_children():
            w.destroy()

        if not self._data:
            ctk.CTkLabel(self._scroll_frame, text="无数据",
                         font=("Microsoft YaHei", 11),
                         text_color="#666666").pack(pady=20)
            return

        for i, row in enumerate(self._data):
            bg = "#1a1a2e" if i % 2 == 0 else "#16213e"
            row_frame = ctk.CTkFrame(self._scroll_frame, fg_color=bg, height=28)
            row_frame.pack(fill="x", pady=1)
            row_frame.pack_propagate(False)

            vals = [
                row.get("date", ""),
                f"{row.get('total_prompt_tokens', 0):,}",
                f"{row.get('total_completion_tokens', 0):,}",
                f"{row.get('total_tokens', 0):,}",
                format_credits(row.get("total_credits", 0)),
                str(row.get("request_count", 0)),
            ]
            widths = [100, 120, 120, 110, 90, 70]
            for val, w in zip(vals, widths):
                ctk.CTkLabel(row_frame, text=val, width=w,
                             font=("Microsoft YaHei", 10),
                             text_color="#cccccc").pack(side="left", padx=2)

    def _export_csv(self):
        if not self._data:
            return
        path = filedialog.asksaveasfilename(
            defaultextension=".csv",
            filetypes=[("CSV files", "*.csv")],
            initialfile=f"mimo_usage_{datetime.now().strftime('%Y%m%d')}.csv"
        )
        if path:
            with open(path, "w", newline="", encoding="utf-8-sig") as f:
                writer = csv.DictWriter(f, fieldnames=[
                    "date", "total_prompt_tokens", "total_completion_tokens",
                    "total_tokens", "total_credits", "request_count"
                ])
                writer.writeheader()
                writer.writerows(self._data)

    def refresh(self):
        self._query()
