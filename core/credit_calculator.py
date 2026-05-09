import yaml
from pathlib import Path
from datetime import datetime, timezone, timedelta
from zoneinfo import ZoneInfo


# 默认模型倍率（会被config.yaml覆盖）
DEFAULT_MULTIPLIERS = {
    "mimo-v2.5-pro": 2.0,
    "mimo-v2.5": 1.0,
    "mimo-v2-flash": 1.0,
    "mimo-v2-omni": 1.0,
    "mimo-v2.5-tts": 0.0,
    "mimo-v2.5-tts-mini": 0.0,
    "_default": 1.0,
}

# 闲时配置
OFF_PEAK_ENABLED = True
OFF_PEAK_START = 0   # 北京时间 0:00
OFF_PEAK_END = 8     # 北京时间 8:00
OFF_PEAK_MULTIPLIER = 0.8

_config_cache = None


def _load_config():
    """从config.yaml加载倍率配置（带缓存）"""
    global _config_cache, DEFAULT_MULTIPLIERS, OFF_PEAK_ENABLED, OFF_PEAK_START, OFF_PEAK_END, OFF_PEAK_MULTIPLIER
    if _config_cache is not None:
        return _config_cache

    config_path = Path(__file__).parent.parent / "config.yaml"
    if config_path.exists():
        with open(config_path, "r", encoding="utf-8") as f:
            _config_cache = yaml.safe_load(f)

        if _config_cache:
            multipliers = _config_cache.get("model_multipliers", {})
            if multipliers:
                DEFAULT_MULTIPLIERS.update(multipliers)

            off_peak = _config_cache.get("off_peak", {})
            OFF_PEAK_ENABLED = off_peak.get("enabled", True)
            OFF_PEAK_START = off_peak.get("start_hour", 0)
            OFF_PEAK_END = off_peak.get("end_hour", 8)
            OFF_PEAK_MULTIPLIER = off_peak.get("multiplier", 0.8)
    else:
        _config_cache = {}

    return _config_cache


def get_model_multiplier(model_name: str) -> float:
    """获取模型的credit倍率"""
    _load_config()
    # 模糊匹配：尝试完整名称、去掉版本号后缀等
    model_lower = model_name.lower().strip()

    if model_lower in DEFAULT_MULTIPLIERS:
        return DEFAULT_MULTIPLIERS[model_lower]

    # 尝试部分匹配
    for key, val in DEFAULT_MULTIPLIERS.items():
        if key != "_default" and key in model_lower:
            return val

    return DEFAULT_MULTIPLIERS.get("_default", 1.0)


def is_off_peak(hour: int = None) -> bool:
    """判断是否闲时（北京时间0:00-8:00）"""
    _load_config()
    if not OFF_PEAK_ENABLED:
        return False

    if hour is None:
        cst = timezone(timedelta(hours=8))
        hour = datetime.now(cst).hour

    if OFF_PEAK_START <= OFF_PEAK_END:
        return OFF_PEAK_START <= hour < OFF_PEAK_END
    else:
        # 跨午夜的情况 (如22:00-06:00)
        return hour >= OFF_PEAK_START or hour < OFF_PEAK_END


def calculate_credit_cost(model_name: str, total_tokens: int,
                          hour: int = None) -> float:
    """计算token消耗的credit成本

    Args:
        model_name: 模型名称
        total_tokens: 总token数
        hour: 请求发生的小时（北京时间），None则取当前时间

    Returns:
        credit成本
    """
    base_multiplier = get_model_multiplier(model_name)

    # TTS模型免费
    if base_multiplier == 0.0:
        return 0.0

    # 闲时折扣
    if is_off_peak(hour):
        return total_tokens * base_multiplier * OFF_PEAK_MULTIPLIER

    return total_tokens * base_multiplier


def format_credits(credits: float) -> str:
    """格式化credit数值为可读字符串"""
    if credits >= 1_000_000:
        return f"{credits / 1_000_000:.2f}M"
    elif credits >= 1_000:
        return f"{credits / 1_000:.1f}K"
    else:
        return f"{credits:.0f}"


def format_tokens(tokens: int) -> str:
    """格式化token数值为可读字符串"""
    if tokens >= 1_000_000:
        return f"{tokens / 1_000_000:.2f}M"
    elif tokens >= 1_000:
        return f"{tokens / 1_000:.1f}K"
    else:
        return str(tokens)
