import logging
from typing import Optional, List
from .registry import register

logger = logging.getLogger(__name__)


@register("send-alerts")
async def action_send_alerts(message: str, channels: Optional[List[str]] = None, **kwargs) -> dict:
    """
    Send an alert message to Telegram and/or Slack.
    
    Params:
        message: Text message to send
        channels: List of channels ["telegram", "slack"] or ["both"]. Defaults to both.
    """
    from alerts.client import send_alert
    result = await send_alert(message, channels)
    return {"action": "send-alerts", "result": result}


@register("log")
async def action_log(message: str, level: str = "info", **kwargs) -> dict:
    """
    Log a message at the specified level.
    
    Params:
        message: Text to log
        level: Log level - info, warning, error, debug
    """
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(f"[RULE ACTION] {message}")
    return {"action": "log", "message": message, "level": level}
