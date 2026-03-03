import logging
import httpx

logger = logging.getLogger(__name__)

async def send_slack(token: str, channel: str, message: str) -> bool:
    """
    Send a message to a Slack channel.
    
    Args:
        token: Slack bot OAuth token (xoxb-...)
        channel: Slack channel name (e.g., mahesh-agent-test)
        message: Message text to send
        
    Returns:
        True if successful, False otherwise
    """
    url = "https://slack.com/api/chat.postMessage"
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/json"
    }
    payload = {
        "channel": channel,
        "text": message
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, headers=headers, timeout=10.0)
            response.raise_for_status()
            data = response.json()
            if not data.get("ok"):
                logger.error(f"Slack API error: {data.get('error')}")
                return False
            logger.info(f"Slack message sent to channel={channel}")
            return True
    except Exception as e:
        logger.error(f"Failed to send Slack message: {e}")
        return False
