import os
import json
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, HTTPException
from pydantic import BaseModel
from dotenv import dotenv_values, load_dotenv
from typing import Optional, Dict, Any
import redis.asyncio as redis

# Load .env into os.environ so os.getenv() works for shared libs (e.g., alerts)
load_dotenv(os.getenv("ENV_FILE_PATH", ".env"))

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)


async def load_seed_rules():
    """Load default-rule.json as seed data into Redis on first boot."""
    default_rule_path = os.getenv("DEFAULT_RULE_PATH", "default-rule.json")

    if not os.path.exists(default_rule_path):
        logger.warning(f"Seed rule file '{default_rule_path}' not found. Skipping.")
        return

    try:
        with open(default_rule_path, "r") as f:
            rule = json.load(f)
    except Exception as e:
        logger.error(f"Error reading {default_rule_path}: {e}")
        return

    service = rule.get("service")
    name = rule.get("name")

    if not service or not name:
        logger.error("Seed rule must have 'service' and 'name' fields.")
        return

    key = f"rule:{service}:{name}"
    existing = await redis_client.get(key)
    if not existing:
        await redis_client.set(key, json.dumps(rule))
        await redis_client.sadd(f"rules:{service}", name)
        logger.info(f"Seeded rule '{name}' for service '{service}'")
    else:
        logger.info(f"Seed rule '{name}' for service '{service}' already exists. Skipping.")


async def load_env_to_redis():
    """Load .env file into Redis under config/messaging:* keys."""
    env_path = os.getenv("ENV_FILE_PATH", ".env")
    if not os.path.exists(env_path):
        logger.warning(f"{env_path} not found. Skipping boot-time config load.")
        return

    config = dotenv_values(env_path)
    if not config:
        logger.info("No configurations found to load during boot.")
        return

    try:
        async with redis_client.pipeline(transaction=True) as pipe:
            for key, value in config.items():
                if value is not None:
                    pipe.set(f"config/messaging:{key}", str(value))
            await pipe.execute()
        logger.info(f"Loaded {len(config)} keys from {env_path} into Redis.")
    except Exception as e:
        logger.error(f"Error loading config to Redis: {e}")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # ── BOOT ──────────────────────────────────────────────
    logger.info("[configurator] Boot starting...")
    await load_env_to_redis()
    await load_seed_rules()
    logger.info("[configurator] Boot complete. Ready to serve rules.")

    yield  # service is live here

    # ── SHUTDOWN ───────────────────────────────────────────
    logger.info("[configurator] Shutdown starting...")
    await redis_client.close()
    logger.info("[configurator] Shutdown complete. Redis connection closed.")


app = FastAPI(title="Configurator", lifespan=lifespan, docs_url="/swagger", redoc_url="/redoc")


# ─────────────────────────────────────────────
# Config endpoints
# ─────────────────────────────────────────────

class ConfigPayload(BaseModel):
    configs: Optional[Dict[str, str]] = None


@app.get("/config")
async def get_config():
    """Retrieve all configurations from Redis."""
    try:
        keys = await redis_client.keys("config/messaging:*")
        if not keys:
            return {"status": "success", "data": {}}
        values = await redis_client.mget(keys)
        data = {k.replace("config/messaging:", ""): v for k, v in zip(keys, values)}
        return {"status": "success", "data": data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/config")
async def load_config(payload: Optional[ConfigPayload] = None):
    """Load .env or provided key-value pairs into Redis config."""
    config = {}
    if payload and payload.configs:
        config = payload.configs
    else:
        env_path = os.getenv("ENV_FILE_PATH", ".env")
        if not os.path.exists(env_path):
            raise HTTPException(status_code=404, detail=".env file not found")
        config = dotenv_values(env_path)

    if not config:
        return {"status": "success", "message": "No configurations found to load"}

    try:
        async with redis_client.pipeline(transaction=True) as pipe:
            for key, value in config.items():
                if value is not None:
                    pipe.set(f"config/messaging:{key}", str(value))
            await pipe.execute()
        return {
            "status": "success",
            "message": "Configuration loaded successfully",
            "keys_loaded": list(config.keys())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))


# ─────────────────────────────────────────────
# Rules endpoints  →  /rules/{service}/...
# ─────────────────────────────────────────────

@app.get("/rules/{service}")
async def list_rules(service: str):
    """List all rules for a specific microservice."""
    names = await redis_client.smembers(f"rules:{service}")
    if not names:
        return []

    keys = [f"rule:{service}:{name}" for name in names]
    values = await redis_client.mget(keys)
    rules = [json.loads(v) for v in values if v]
    return rules


@app.get("/rules/{service}/{name}")
async def get_rule(service: str, name: str):
    """Get a specific rule by service and name."""
    rule_str = await redis_client.get(f"rule:{service}:{name}")
    if not rule_str:
        raise HTTPException(status_code=404, detail=f"Rule '{name}' not found for service '{service}'")
    return json.loads(rule_str)


async def notify_service(service: str, event: str, rule: Dict[str, Any]):
    """Publish a rule change notification with the full rule embedded."""
    channel = f"rules:{service}:changes"
    message = json.dumps({"event": event, "service": service, "rule": rule})
    await redis_client.publish(channel, message)
    logger.info(f"Published '{event}' on '{channel}' for rule '{rule.get('name')}'")


@app.post("/rules/{service}")
async def create_rule(service: str, rule: Dict[str, Any]):
    """Create a new rule for a service. Rule must include a 'name' field."""
    name = rule.get("name")
    if not name:
        raise HTTPException(status_code=400, detail="Rule must have a 'name' field")

    rule["service"] = service
    key = f"rule:{service}:{name}"

    existing = await redis_client.get(key)
    if existing:
        raise HTTPException(status_code=409, detail=f"Rule '{name}' already exists. Use PUT to update.")

    await redis_client.set(key, json.dumps(rule))
    await redis_client.sadd(f"rules:{service}", name)
    await notify_service(service, "rule_created", rule)
    return {"status": "created", "service": service, **rule}


@app.put("/rules/{service}/{name}")
async def upsert_rule(service: str, name: str, rule: Dict[str, Any]):
    """Create or update a rule. Merges fields — set a field to '' to remove it."""
    rule["service"] = service
    rule["name"] = name
    key = f"rule:{service}:{name}"

    existing_str = await redis_client.get(key)
    if existing_str:
        existing = json.loads(existing_str)
        for k, v in rule.items():
            if v == "":
                existing.pop(k, None)
            else:
                existing[k] = v
        rule = existing
        status = "updated"
    else:
        status = "created"

    await redis_client.set(key, json.dumps(rule))
    await redis_client.sadd(f"rules:{service}", name)
    await notify_service(service, f"rule_{status}", rule)
    return {"status": status, "service": service, **rule}


@app.delete("/rules/{service}/{name}")
async def delete_rule(service: str, name: str):
    """Delete a rule by service and name."""
    key = f"rule:{service}:{name}"
    existing_str = await redis_client.get(key)
    if not existing_str:
        raise HTTPException(status_code=404, detail=f"Rule '{name}' not found for service '{service}'")

    existing = json.loads(existing_str)
    await redis_client.delete(key)
    await redis_client.srem(f"rules:{service}", name)
    # Pass the full rule so subscribers know which rule was deleted
    await notify_service(service, "rule_deleted", existing)
    return {"status": "deleted", "service": service, "name": name}
