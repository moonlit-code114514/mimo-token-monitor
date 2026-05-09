-- MiMo Token Monitor 数据库架构

PRAGMA journal_mode=WAL;
PRAGMA foreign_keys=ON;

-- 用量记录
CREATE TABLE IF NOT EXISTS usage_records (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    timestamp TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    model TEXT NOT NULL,
    prompt_tokens INTEGER NOT NULL DEFAULT 0,
    completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    credit_cost REAL NOT NULL DEFAULT 0,
    source TEXT NOT NULL DEFAULT 'scraper'
);

-- 每日汇总
CREATE TABLE IF NOT EXISTS daily_summary (
    date TEXT PRIMARY KEY,
    total_prompt_tokens INTEGER NOT NULL DEFAULT 0,
    total_completion_tokens INTEGER NOT NULL DEFAULT 0,
    total_tokens INTEGER NOT NULL DEFAULT 0,
    total_credits REAL NOT NULL DEFAULT 0,
    request_count INTEGER NOT NULL DEFAULT 0
);

-- Credit Plan（单行）
CREATE TABLE IF NOT EXISTS credit_plan (
    id INTEGER PRIMARY KEY DEFAULT 1,
    total_credits REAL NOT NULL DEFAULT 0,
    used_credits REAL NOT NULL DEFAULT 0,
    remaining_credits REAL NOT NULL DEFAULT 0,
    expiry_date TEXT,
    updated_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    CHECK (id = 1)
);

-- 告警规则
CREATE TABLE IF NOT EXISTS alert_rules (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    name TEXT NOT NULL,
    rule_type TEXT NOT NULL,
    threshold REAL NOT NULL,
    severity TEXT NOT NULL DEFAULT 'warning',
    enabled INTEGER NOT NULL DEFAULT 1,
    cooldown_minutes INTEGER NOT NULL DEFAULT 60
);

-- 告警历史
CREATE TABLE IF NOT EXISTS alert_history (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    rule_id INTEGER NOT NULL,
    triggered_at TEXT NOT NULL DEFAULT (datetime('now','localtime')),
    message TEXT NOT NULL,
    severity TEXT NOT NULL,
    notified INTEGER NOT NULL DEFAULT 0,
    FOREIGN KEY (rule_id) REFERENCES alert_rules(id)
);

-- 通知渠道
CREATE TABLE IF NOT EXISTS notification_channels (
    id INTEGER PRIMARY KEY AUTOINCREMENT,
    channel_type TEXT NOT NULL,
    name TEXT NOT NULL,
    config TEXT NOT NULL,
    enabled INTEGER NOT NULL DEFAULT 1
);

-- 应用设置
CREATE TABLE IF NOT EXISTS app_settings (
    key TEXT PRIMARY KEY,
    value TEXT NOT NULL
);

-- 索引
CREATE INDEX IF NOT EXISTS idx_usage_timestamp ON usage_records(timestamp);
CREATE INDEX IF NOT EXISTS idx_usage_model ON usage_records(model);
CREATE INDEX IF NOT EXISTS idx_alert_history_triggered ON alert_history(triggered_at);
