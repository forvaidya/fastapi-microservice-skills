import os
import logging
from typing import Optional, List

from .telegram import send_telegram
from .slack import send_slack

logger = logging.getLogger(__name__)

async def send_alert(
    message: str,
    channels: Optional[List[str]] = None
) -> dict:
    """
    Unified alert sender for Telegram and Slack.
    Reads credentials from environment variables.
    
    Args:
        message: Message text to send
        channels: List of channels to send to. 
                  Options: ["telegram", "slack", "both"] 
                  Defaults to ["both"] if not specified.
    
    Returns:
        dict with status per channel
    """
    if channels is None:
        channels = ["both"]

    # Expand "both" shorthand
    resolved = set()
    for ch in channels:
        if ch == "both":
            resolved.add("telegram")
            resolved.add("slack")
        else:
            resolved.add(ch)
    
    results = {}
    
    if "telegram" in resolved:
        token = os.getenv("BOT_TOKEN")
        chat_id = os.getenv("APPROVED_USERS")
        if token and chat_id:
            results["telegram"] = await send_telegram(token, chat_id, message)
        else:
            logger.warning("Telegram credentials not found in environment (BOT_TOKEN, APPROVED_USERS)")
            results["telegram"] = False

    if "slack" in resolved:
        token = os.getenv("SLACK_ACCESS_KEY")
        channel = os.getenv("SLACK_CHANNEL")
        if token and channel:
            results["slack"] = await send_slack(token, channel, message)
        else:
            logger.warning("Slack credentials not found in environment (SLACK_ACCESS_KEY, SLACK_CHANNEL)")
            results["slack"] = False

    return results
