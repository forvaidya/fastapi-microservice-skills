import os
import json
import logging
import asyncio
from contextlib import asynccontextmanager
from fastapi import FastAPI
from pydantic import BaseModel
from dotenv import load_dotenv
from typing import Any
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

# In-memory rules cache
_rules_cache: list = []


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


@register("freeze-account")
async def action_freeze_account(account_id: str, reason: str = "suspicious activity", notify: bool = True, **kwargs):
    """
    Imaginary action: freezes a customer account and optionally alerts the team.
    In real life this would call a DB or internal API.
    """
    logger.warning(f"[FREEZE] Account '{account_id}' frozen. Reason: {reason}")
    # Imaginary DB call
    logger.info(f"[FREEZE] → calling internal /accounts/{account_id}/freeze")
    logger.info(f"[FREEZE] → audit log written")

    if notify:
        await send_alert(
            f"🚨 Account Frozen\nAccount: {account_id}\nReason: {reason}",
            channels=["slack", "telegram"]
        )

    return {"action": "freeze-account", "account_id": account_id, "frozen": True, "notified": notify}


@register("refund-payment")
async def action_refund_payment(payment_id: str, amount: float, reason: str = "customer request", **kwargs):
    """
    Imaginary action: issues a refund for a payment.
    """
    logger.info(f"[REFUND] Processing refund for payment '{payment_id}', amount={amount}, reason={reason}")
    # Imaginary payment gateway call
    logger.info(f"[REFUND] → calling payment gateway refund API")
    logger.info(f"[REFUND] → refund_id=REF-{payment_id[:6].upper()} issued")

    await send_alert(
        f"💸 Refund Issued\nPayment: {payment_id}\nAmount: ${amount}\nReason: {reason}",
        channels=["slack"]
    )
    return {"action": "refund-payment", "payment_id": payment_id, "amount": amount, "refund_issued": True}


# ─────────────────────────────────────────────
# Boot: fetch and execute own rules
# ─────────────────────────────────────────────

async def reload_rules():
    """Fetch latest rules from configurator and update in-memory cache.

    Fetches both:
    1. Service-scoped rules (for this service only)
    2. Global rules (for all services, service='*')
    """
    global _rules_cache
    try:
        async with httpx.AsyncClient() as client:
            # Fetch service-scoped rules
            response_service = await client.get(
                f"{CONFIGURATOR_URL}/rules/{SERVICE_NAME}",
                timeout=5.0
            )
            response_service.raise_for_status()
            service_rules = response_service.json()

            # Fetch global rules (service='*')
            response_global = await client.get(
                f"{CONFIGURATOR_URL}/rules/*",
                timeout=5.0
            )
            response_global.raise_for_status()
            global_rules = response_global.json()

            # Combine both: service rules + global rules
            _rules_cache = service_rules + global_rules
            logger.info(f"Rules cache updated: {len(service_rules)} service + {len(global_rules)} global = {len(_rules_cache)} total rule(s) loaded")
    except Exception as e:
        logger.warning(f"Could not fetch rules from configurator: {e}")


async def fetch_and_run_rules(event: str, context: dict = {}):
    """Evaluate cached rules for the given event context."""
    context["event"] = event
    rules = _rules_cache
    logger.info(f"Evaluating {len(rules)} rule(s) for event='{event}'")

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


def _patch_cache(event: str, rule: dict):
    """
    Patch the in-memory rules cache directly from pub/sub message.
    No HTTP call needed — the full rule is embedded in the notification.
    """
    global _rules_cache
    name = rule.get("name")

    if event == "rule_created":
        _rules_cache.append(rule)
        logger.info(f"Cache: added rule '{name}' ({len(_rules_cache)} total)")

    elif event == "rule_updated":
        _rules_cache = [r if r["name"] != name else rule for r in _rules_cache]
        logger.info(f"Cache: updated rule '{name}'")

    elif event == "rule_deleted":
        _rules_cache = [r for r in _rules_cache if r["name"] != name]
        logger.info(f"Cache: removed rule '{name}' ({len(_rules_cache)} remaining)")


async def watch_rule_changes():
    """
    Subscribe to Redis pub/sub channels.
    When configurator pushes a change, patch the local cache directly
    from the embedded rule — zero HTTP calls needed.

    Subscribes to TWO channels:
    1. Service-scoped changes: rules:{SERVICE_NAME}:changes
    2. Global changes: rules:*:changes
    """
    service_channel = f"rules:{SERVICE_NAME}:changes"
    global_channel = "rules:*:changes"

    pubsub_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)
    pubsub = pubsub_client.pubsub()

    await pubsub.subscribe(service_channel, global_channel)
    logger.info(f"Subscribed to '{service_channel}' and '{global_channel}' (TCP socket open, waiting for push)")

    try:
        async for message in pubsub.listen():
            if message["type"] == "message":
                data = json.loads(message["data"])
                event = data["event"]
                rule = data["rule"]
                channel = message.get("channel", "unknown")
                scope = "global" if channel == global_channel else "service"
                logger.info(f"Rule change received ({scope}): {event} → '{rule.get('name')}'")
                _patch_cache(event, rule)
    except asyncio.CancelledError:
        logger.info("Rule watcher shutting down.")
    finally:
        await pubsub.unsubscribe(service_channel, global_channel)
        await pubsub_client.close()


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── BOOT ──────────────────────────────────────────────
    logger.info(f"[{SERVICE_NAME}] Boot starting...")
    await reload_rules()
    await fetch_and_run_rules(event="system_boot")
    watcher_task = asyncio.create_task(watch_rule_changes())
    logger.info(f"[{SERVICE_NAME}] Boot complete. {len(_rules_cache)} rule(s) active.")
    
    yield  # service is live here
    
    # ── SHUTDOWN ───────────────────────────────────────────
    logger.info(f"[{SERVICE_NAME}] Shutdown starting...")
    await fetch_and_run_rules(event="system_shutdown")
    watcher_task.cancel()
    try:
        await watcher_task
    except asyncio.CancelledError:
        pass
    await redis_client.close()
    logger.info(f"[{SERVICE_NAME}] Shutdown complete.")


app = FastAPI(title="Payment Service", lifespan=lifespan)


# ─────────────────────────────────────────────
# Endpoints
# ─────────────────────────────────────────────

class EventPayload(BaseModel):
    event: str
    context: dict[str, Any] = {}


@app.get("/health")
async def health():
    return {"service": SERVICE_NAME, "status": "ok"}


@app.post("/run-rules")
async def run_rules(payload: EventPayload):
    """Manually trigger rule evaluation for a given event and context."""
    await fetch_and_run_rules(event=payload.event, context=payload.context)
    return {"status": "ok", "event": payload.event, "context": payload.context}
