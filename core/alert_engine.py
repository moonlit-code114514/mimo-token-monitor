import logging
import json
from datetime import datetime, timedelta

from db.database import Database

logger = logging.getLogger(__name__)


class AlertEngine:
    """告警引擎：评估规则、触发告警、分发通知"""

    def __init__(self, db: Database, alert_config: dict = None):
        self.db = db
        self.config = alert_config or {}

    def check_all(self) -> list:
        """检查所有启用的告警规则，返回触发的告警列表"""
        triggered = []
        rules = self.db.get_alert_rules(enabled_only=True)
        plan = self.db.get_credit_plan()

        for rule in rules:
            try:
                alert = self._evaluate_rule(rule, plan)
                if alert:
                    triggered.append(alert)
            except Exception as e:
                logger.error(f"评估规则 '{rule['name']}' 失败: {e}")

        return triggered

    def _evaluate_rule(self, rule: dict, plan: dict | None) -> dict | None:
        """评估单条规则，返回None或告警字典"""
        rule_type = rule["rule_type"]
        threshold = rule["threshold"]
        rule_id = rule["id"]

        # 检查冷却
        if self._is_in_cooldown(rule_id, rule["cooldown_minutes"]):
            return None

        message = None
        severity = rule["severity"]

        if rule_type == "remaining_pct":
            if not plan or plan["total_credits"] <= 0:
                return None
            remaining_pct = plan["remaining_credits"] / plan["total_credits"] * 100
            if remaining_pct < threshold:
                message = f"剩余配额 {remaining_pct:.1f}% 低于阈值 {threshold}%"

        elif rule_type == "daily_surge":
            today_credits = self.db.get_today_usage().get("total_credits", 0)
            avg_credits = self.db.get_7day_avg_credits()
            if avg_credits > 0 and today_credits > avg_credits * (1 + threshold / 100):
                surge_pct = (today_credits / avg_credits - 1) * 100
                message = f"日用量突增 {surge_pct:.0f}%，超过7日均值 {threshold}%"

        elif rule_type == "expiry_days":
            if not plan or not plan.get("expiry_date"):
                return None
            try:
                exp = datetime.strptime(plan["expiry_date"], "%Y-%m-%d")
                days_left = (exp - datetime.now()).days
                if days_left < threshold:
                    message = f"配额将在 {days_left} 天后过期"
            except ValueError:
                return None

        if message:
            alert_id = self.db.insert_alert(rule_id, message, severity)
            logger.warning(f"告警触发 [{severity}]: {message}")
            # 异步发送通知
            self._dispatch_notification(message, severity)
            return {
                "id": alert_id,
                "rule_id": rule_id,
                "rule_name": rule["name"],
                "message": message,
                "severity": severity,
            }

        return None

    def _is_in_cooldown(self, rule_id: int, cooldown_minutes: int) -> bool:
        """检查规则是否在冷却期内"""
        last_time = self.db.get_last_alert_time(rule_id)
        if not last_time:
            return False
        try:
            last_dt = datetime.strptime(last_time, "%Y-%m-%d %H:%M:%S")
            return (datetime.now() - last_dt) < timedelta(minutes=cooldown_minutes)
        except ValueError:
            return False

    def _dispatch_notification(self, message: str, severity: str):
        """分发告警到所有启用的通知渠道"""
        channels = self.db.get_notification_channels(enabled_only=True)
        full_msg = f"[MiMo Monitor] [{severity.upper()}]\n{message}\n时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}"

        for ch in channels:
            try:
                if ch["channel_type"] == "dingtalk":
                    self._send_dingtalk(ch, full_msg)
                elif ch["channel_type"] == "wecom":
                    self._send_wecom(ch, full_msg)
                elif ch["channel_type"] == "email":
                    self._send_email(ch, full_msg)
                elif ch["channel_type"] == "webhook":
                    self._send_webhook(ch, full_msg, severity)
            except Exception as e:
                logger.error(f"通知发送失败 [{ch['name']}]: {e}")

    def _send_dingtalk(self, channel: dict, message: str):
        import httpx
        config = json.loads(channel["config"])
        url = config.get("url", "")
        secret = config.get("secret", "")
        if not url:
            return
        # 签名（如果有secret）
        if secret:
            import hmac
            import hashlib
            import base64
            import urllib.parse
            timestamp = str(int(datetime.now().timestamp() * 1000))
            string_to_sign = f"{timestamp}\n{secret}"
            hmac_code = hmac.new(
                secret.encode("utf-8"),
                string_to_sign.encode("utf-8"),
                digestmod=hashlib.sha256
            ).digest()
            sign = urllib.parse.quote_plus(base64.b64encode(hmac_code))
            url = f"{url}&timestamp={timestamp}&sign={sign}"

        resp = httpx.post(url, json={
            "msgtype": "text",
            "text": {"content": message}
        }, timeout=10)
        logger.info(f"钉钉通知: {resp.status_code}")

    def _send_wecom(self, channel: dict, message: str):
        import httpx
        config = json.loads(channel["config"])
        url = config.get("url", "")
        if not url:
            return
        resp = httpx.post(url, json={
            "msgtype": "text",
            "text": {"content": message}
        }, timeout=10)
        logger.info(f"企业微信通知: {resp.status_code}")

    def _send_email(self, channel: dict, message: str):
        import smtplib
        from email.mime.text import MIMEText
        config = json.loads(channel["config"])
        smtp_host = config.get("smtp_host", "")
        smtp_port = config.get("smtp_port", 465)
        username = config.get("username", "")
        password = config.get("password", "")
        to_addrs = config.get("to", [])

        if not all([smtp_host, username, password, to_addrs]):
            return

        msg = MIMEText(message, "plain", "utf-8")
        msg["Subject"] = "MiMo Token Monitor 告警"
        msg["From"] = username
        msg["To"] = ", ".join(to_addrs)

        with smtplib.SMTP_SSL(smtp_host, smtp_port) as server:
            server.login(username, password)
            server.sendmail(username, to_addrs, msg.as_string())
        logger.info(f"邮件通知已发送至 {to_addrs}")

    def _send_webhook(self, channel: dict, message: str, severity: str):
        import httpx
        config = json.loads(channel["config"])
        url = config.get("url", "")
        if not url:
            return
        resp = httpx.post(url, json={
            "app": "mimo-monitor",
            "severity": severity,
            "message": message,
            "timestamp": datetime.now().isoformat(),
        }, timeout=10)
        logger.info(f"Webhook通知: {resp.status_code}")
