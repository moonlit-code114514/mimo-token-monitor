from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional


class UsageRecord(BaseModel):
    timestamp: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))
    model: str
    prompt_tokens: int = 0
    completion_tokens: int = 0
    total_tokens: int = 0
    credit_cost: float = 0.0
    source: str = "scraper"


class CreditPlan(BaseModel):
    total_credits: float = 0.0
    used_credits: float = 0.0
    remaining_credits: float = 0.0
    expiry_date: Optional[str] = None
    updated_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

    @property
    def remaining_pct(self) -> float:
        if self.total_credits <= 0:
            return 0.0
        return self.remaining_credits / self.total_credits * 100

    @property
    def used_pct(self) -> float:
        if self.total_credits <= 0:
            return 0.0
        return self.used_credits / self.total_credits * 100

    @property
    def days_until_expiry(self) -> int | None:
        if not self.expiry_date:
            return None
        try:
            exp = datetime.strptime(self.expiry_date, "%Y-%m-%d")
            return (exp - datetime.now()).days
        except ValueError:
            return None


class AlertRule(BaseModel):
    id: Optional[int] = None
    name: str
    rule_type: str  # remaining_pct | daily_surge | expiry_days
    threshold: float
    severity: str = "warning"
    enabled: int = 1
    cooldown_minutes: int = 60


class AlertEvent(BaseModel):
    rule_id: int
    message: str
    severity: str
    triggered_at: str = Field(default_factory=lambda: datetime.now().strftime("%Y-%m-%d %H:%M:%S"))


class NotificationChannel(BaseModel):
    id: Optional[int] = None
    channel_type: str  # dingtalk | wecom | email
    name: str
    config: str  # JSON string
    enabled: int = 1


class DailySummary(BaseModel):
    date: str
    total_prompt_tokens: int = 0
    total_completion_tokens: int = 0
    total_tokens: int = 0
    total_credits: float = 0.0
    request_count: int = 0


class ScraperResult(BaseModel):
    success: bool
    usage_records: list[UsageRecord] = []
    credit_plan: Optional[CreditPlan] = None
    error: Optional[str] = None
