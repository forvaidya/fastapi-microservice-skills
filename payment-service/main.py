import os
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI
from dotenv import load_dotenv
import httpx
import redis.asyncio as redis

from actions.registry import register, execute
from alerts.client import send_alert

load_dotenv(os.getenv("ENV_FILE_PATH", ".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

SERVICE_NAME = "payment-service"
CONFIGURATOR_URL = os.getenv("CONFIGURATOR_URL", "http://localhost:8002")
REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


# ─────────────────────────────────────────────
# Register actions this service can handle
# ─────────────────────────────────────────────

@register("send-alerts")
async def action_send_alerts(message: str, channels=None, **kwargs):
    return await send_alert(message, channels)

@register("log")
async def action_log(message: str, level: str = "info", **kwargs):
    log_fn = getattr(logger, level.lower(), logger.info)
    log_fn(f"[RULE] {message}")
    return {"logged": True}


# ─────────────────────────────────────────────
# Boot: fetch and execute own rules
# ─────────────────────────────────────────────

async def fetch_and_run_rules(event: str, context: dict = {}):
    """Fetch rules for this service from configurator and execute matching ones."""
    context["event"] = event
    try:
        async with httpx.AsyncClient() as client:
            response = await client.get(
                f"{CONFIGURATOR_URL}/rules/{SERVICE_NAME}",
                timeout=5.0
            )
            response.raise_for_status()
            rules = response.json()
    except Exception as e:
        logger.warning(f"Could not fetch rules from configurator: {e}")
        return

    logger.info(f"Fetched {len(rules)} rule(s) for '{SERVICE_NAME}'")

    for rule in rules:
        condition = rule.get("condition", "False")
        try:
            if eval(condition, {}, context):
                action = rule.get("action")
                params = rule.get("params", {})
                result = await execute(action, params)
                logger.info(f"Rule '{rule['name']}' executed → {result}")
        except Exception as e:
            logger.error(f"Error executing rule '{rule.get('name')}': {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info(f"Starting {SERVICE_NAME}...")
    await fetch_and_run_rules(event="system_boot")
    yield
    await redis_client.close()


app = FastAPI(title="Payment Service", lifespan=lifespan)


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

@app.get("/health")
async def health():
    return {"service": SERVICE_NAME, "status": "ok"}
