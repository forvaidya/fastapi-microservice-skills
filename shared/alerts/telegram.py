import logging
import httpx

logger = logging.getLogger(__name__)

async def send_telegram(token: str, chat_id: str, message: str) -> bool:
    """
    Send a message to a Telegram chat.
    
    Args:
        token: Telegram bot token
        chat_id: Telegram chat/user ID
        message: Message text to send
        
    Returns:
        True if successful, False otherwise
    """
    url = f"https://api.telegram.org/bot{token}/sendMessage"
    payload = {
        "chat_id": chat_id,
        "text": message,
        "parse_mode": "HTML"
    }
    
    try:
        async with httpx.AsyncClient() as client:
            response = await client.post(url, json=payload, timeout=10.0)
            response.raise_for_status()
            logger.info(f"Telegram message sent to chat_id={chat_id}")
            return True
    except Exception as e:
        logger.error(f"Failed to send Telegram message: {e}")
        return False
