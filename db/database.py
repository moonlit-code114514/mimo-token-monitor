import sqlite3
import os
import threading
from pathlib import Path
from datetime import datetime, timedelta


class Database:
    """SQLite数据库管理类，线程安全，WAL模式"""

    def __init__(self, db_path: str = "data/mimo_usage.db"):
        self.db_path = db_path
        self._lock = threading.Lock()
        self._ensure_dir()
        self._conn = sqlite3.connect(db_path, check_same_thread=False)
        self._conn.row_factory = sqlite3.Row
        self._init_schema()

    def _ensure_dir(self):
        Path(self.db_path).parent.mkdir(parents=True, exist_ok=True)

    def _init_schema(self):
        schema_path = Path(__file__).parent / "schema.sql"
        with open(schema_path, "r", encoding="utf-8") as f:
            self._conn.executescript(f.read())
        self._conn.commit()

    def close(self):
        with self._lock:
            self._conn.close()

    # ─── usage_records ───────────────────────────────────────

    def insert_usage(self, model: str, prompt_tokens: int, completion_tokens: int,
                     total_tokens: int, credit_cost: float, source: str = "scraper",
                     timestamp: str = None):
        with self._lock:
            ts = timestamp or datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            self._conn.execute(
                """INSERT INTO usage_records
                   (timestamp, model, prompt_tokens, completion_tokens, total_tokens, credit_cost, source)
                   VALUES (?, ?, ?, ?, ?, ?, ?)""",
                (ts, model, prompt_tokens, completion_tokens, total_tokens, credit_cost, source)
            )
            self._conn.commit()
            # 同时更新daily_summary
            date = ts[:10]
            self._upsert_daily_summary(date, prompt_tokens, completion_tokens,
                                       total_tokens, credit_cost)

    def _upsert_daily_summary(self, date: str, prompt_tokens: int,
                              completion_tokens: int, total_tokens: int,
                              credit_cost: float):
        self._conn.execute("""
            INSERT INTO daily_summary (date, total_prompt_tokens, total_completion_tokens,
                                       total_tokens, total_credits, request_count)
            VALUES (?, ?, ?, ?, ?, 1)
            ON CONFLICT(date) DO UPDATE SET
                total_prompt_tokens = total_prompt_tokens + excluded.total_prompt_tokens,
                total_completion_tokens = total_completion_tokens + excluded.total_completion_tokens,
                total_tokens = total_tokens + excluded.total_tokens,
                total_credits = total_credits + excluded.total_credits,
                request_count = request_count + 1
        """, (date, prompt_tokens, completion_tokens, total_tokens, credit_cost))
        self._conn.commit()

    def get_usage_range(self, start_date: str, end_date: str) -> list:
        with self._lock:
            rows = self._conn.execute(
                """SELECT * FROM usage_records
                   WHERE timestamp >= ? AND timestamp < ?
                   ORDER BY timestamp DESC""",
                (start_date, end_date)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_today_usage(self) -> dict:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            row = self._conn.execute(
                """SELECT COALESCE(SUM(total_tokens), 0) as total_tokens,
                          COALESCE(SUM(credit_cost), 0) as total_credits,
                          COALESCE(SUM(prompt_tokens), 0) as total_prompt,
                          COALESCE(SUM(completion_tokens), 0) as total_completion,
                          COUNT(*) as request_count
                   FROM usage_records WHERE date(timestamp) = ?""",
                (today,)
            ).fetchone()
            return dict(row) if row else {}

    def get_daily_summary_range(self, start_date: str, end_date: str) -> list:
        with self._lock:
            rows = self._conn.execute(
                """SELECT * FROM daily_summary
                   WHERE date >= ? AND date <= ?
                   ORDER BY date DESC""",
                (start_date, end_date)
            ).fetchall()
            return [dict(r) for r in rows]

    def get_last_7days_summary(self) -> list:
        end = datetime.now().strftime("%Y-%m-%d")
        start = (datetime.now() - timedelta(days=6)).strftime("%Y-%m-%d")
        return self.get_daily_summary_range(start, end)

    def get_today_model_breakdown(self) -> list:
        today = datetime.now().strftime("%Y-%m-%d")
        with self._lock:
            rows = self._conn.execute(
                """SELECT model,
                          SUM(total_tokens) as total_tokens,
                          SUM(credit_cost) as total_credits
                   FROM usage_records
                   WHERE date(timestamp) = ?
                   GROUP BY model
                   ORDER BY total_credits DESC""",
                (today,)
            ).fetchall()
            return [dict(r) for r in rows]

    # ─── credit_plan ────────────────────────────────────────

    def get_credit_plan(self) -> dict | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT * FROM credit_plan WHERE id = 1"
            ).fetchone()
            return dict(row) if row else None

    def set_credit_plan(self, total_credits: float, used_credits: float = None,
                        remaining_credits: float = None, expiry_date: str = None):
        with self._lock:
            now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
            if used_credits is None:
                used_credits = self._get_total_used_credits()
            if remaining_credits is None:
                remaining_credits = max(0, total_credits - used_credits)

            self._conn.execute("""
                INSERT INTO credit_plan (id, total_credits, used_credits, remaining_credits,
                                         expiry_date, updated_at)
                VALUES (1, ?, ?, ?, ?, ?)
                ON CONFLICT(id) DO UPDATE SET
                    total_credits = excluded.total_credits,
                    used_credits = excluded.used_credits,
                    remaining_credits = excluded.remaining_credits,
                    expiry_date = COALESCE(excluded.expiry_date, credit_plan.expiry_date),
                    updated_at = excluded.updated_at
            """, (total_credits, used_credits, remaining_credits, expiry_date, now))
            self._conn.commit()

    def update_credit_plan_used(self):
        """根据usage_records更新已用credits"""
        with self._lock:
            used = self._get_total_used_credits()
            plan = self.get_credit_plan()
            if plan:
                remaining = max(0, plan["total_credits"] - used)
                now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
                self._conn.execute(
                    """UPDATE credit_plan SET used_credits = ?, remaining_credits = ?,
                       updated_at = ? WHERE id = 1""",
                    (used, remaining, now)
                )
                self._conn.commit()

    def _get_total_used_credits(self) -> float:
        row = self._conn.execute(
            "SELECT COALESCE(SUM(credit_cost), 0) as total FROM usage_records"
        ).fetchone()
        return row["total"] if row else 0.0

    # ─── alert_rules ────────────────────────────────────────

    def get_alert_rules(self, enabled_only: bool = True) -> list:
        with self._lock:
            sql = "SELECT * FROM alert_rules"
            if enabled_only:
                sql += " WHERE enabled = 1"
            rows = self._conn.execute(sql).fetchall()
            return [dict(r) for r in rows]

    def insert_alert_rule(self, name: str, rule_type: str, threshold: float,
                          severity: str = "warning", enabled: int = 1,
                          cooldown_minutes: int = 60) -> int:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO alert_rules (name, rule_type, threshold, severity, enabled, cooldown_minutes)
                   VALUES (?, ?, ?, ?, ?, ?)""",
                (name, rule_type, threshold, severity, enabled, cooldown_minutes)
            )
            self._conn.commit()
            return cur.lastrowid

    def update_alert_rule(self, rule_id: int, **kwargs):
        with self._lock:
            fields = ", ".join(f"{k} = ?" for k in kwargs)
            values = list(kwargs.values()) + [rule_id]
            self._conn.execute(
                f"UPDATE alert_rules SET {fields} WHERE id = ?", values
            )
            self._conn.commit()

    def delete_alert_rule(self, rule_id: int):
        with self._lock:
            self._conn.execute("DELETE FROM alert_rules WHERE id = ?", (rule_id,))
            self._conn.commit()

    def seed_default_rules(self, rules: list):
        """仅在表为空时插入默认规则"""
        with self._lock:
            count = self._conn.execute("SELECT COUNT(*) FROM alert_rules").fetchone()[0]
            if count == 0:
                for r in rules:
                    self._conn.execute(
                        """INSERT INTO alert_rules (name, rule_type, threshold, severity, cooldown_minutes)
                           VALUES (?, ?, ?, ?, ?)""",
                        (r["name"], r["rule_type"], r["threshold"],
                         r.get("severity", "warning"), r.get("cooldown_minutes", 60))
                    )
                self._conn.commit()

    # ─── alert_history ──────────────────────────────────────

    def get_alert_history(self, limit: int = 50) -> list:
        with self._lock:
            rows = self._conn.execute(
                """SELECT ah.*, ar.name as rule_name
                   FROM alert_history ah
                   LEFT JOIN alert_rules ar ON ah.rule_id = ar.id
                   ORDER BY ah.triggered_at DESC LIMIT ?""",
                (limit,)
            ).fetchall()
            return [dict(r) for r in rows]

    def insert_alert(self, rule_id: int, message: str, severity: str) -> int:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO alert_history (rule_id, message, severity)
                   VALUES (?, ?, ?)""",
                (rule_id, message, severity)
            )
            self._conn.commit()
            return cur.lastrowid

    def get_last_alert_time(self, rule_id: int) -> str | None:
        with self._lock:
            row = self._conn.execute(
                """SELECT triggered_at FROM alert_history
                   WHERE rule_id = ? ORDER BY triggered_at DESC LIMIT 1""",
                (rule_id,)
            ).fetchone()
            return row["triggered_at"] if row else None

    # ─── notification_channels ──────────────────────────────

    def get_notification_channels(self, enabled_only: bool = True) -> list:
        with self._lock:
            sql = "SELECT * FROM notification_channels"
            if enabled_only:
                sql += " WHERE enabled = 1"
            rows = self._conn.execute(sql).fetchall()
            return [dict(r) for r in rows]

    def insert_notification_channel(self, channel_type: str, name: str,
                                    config: str, enabled: int = 1) -> int:
        with self._lock:
            cur = self._conn.execute(
                """INSERT INTO notification_channels (channel_type, name, config, enabled)
                   VALUES (?, ?, ?, ?)""",
                (channel_type, name, config, enabled)
            )
            self._conn.commit()
            return cur.lastrowid

    def update_notification_channel(self, channel_id: int, **kwargs):
        with self._lock:
            fields = ", ".join(f"{k} = ?" for k in kwargs)
            values = list(kwargs.values()) + [channel_id]
            self._conn.execute(
                f"UPDATE notification_channels SET {fields} WHERE id = ?", values
            )
            self._conn.commit()

    def delete_notification_channel(self, channel_id: int):
        with self._lock:
            self._conn.execute("DELETE FROM notification_channels WHERE id = ?", (channel_id,))
            self._conn.commit()

    # ─── app_settings ───────────────────────────────────────

    def get_setting(self, key: str, default: str = None) -> str | None:
        with self._lock:
            row = self._conn.execute(
                "SELECT value FROM app_settings WHERE key = ?", (key,)
            ).fetchone()
            return row["value"] if row else default

    def set_setting(self, key: str, value: str):
        with self._lock:
            self._conn.execute(
                """INSERT INTO app_settings (key, value) VALUES (?, ?)
                   ON CONFLICT(key) DO UPDATE SET value = excluded.value""",
                (key, value)
            )
            self._conn.commit()

    def get_7day_avg_credits(self) -> float:
        with self._lock:
            end = datetime.now().strftime("%Y-%m-%d")
            start = (datetime.now() - timedelta(days=7)).strftime("%Y-%m-%d")
            row = self._conn.execute(
                """SELECT AVG(total_credits) as avg_credits FROM daily_summary
                   WHERE date >= ? AND date < ?""",
                (start, end)
            ).fetchone()
            return row["avg_credits"] if row and row["avg_credits"] else 0.0
