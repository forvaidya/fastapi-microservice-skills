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

try:
    from alerts.client import send_alert
    ALERTS_AVAILABLE = True
except ImportError:
    ALERTS_AVAILABLE = False
    logging.getLogger(__name__).warning("alerts library not available; alert sending disabled")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

REDIS_HOST = os.getenv("REDIS_HOST", "localhost")
REDIS_PORT = int(os.getenv("REDIS_PORT", 6379))

# Initialize async Redis client
redis_client = redis.Redis(host=REDIS_HOST, port=REDIS_PORT, decode_responses=True)

async def load_initial_docs():
    initial_docs = []
    default_rule_path = os.getenv("DEFAULT_RULE_PATH", "default-rule.json")
    
    if os.path.exists(default_rule_path):
        try:
            with open(default_rule_path, "r") as f:
                initial_docs.append(json.load(f))
        except Exception as e:
            logger.error(f"Error reading {default_rule_path}: {e}")
    else:
        logger.warning(f"Default rule file {default_rule_path} not found.")
        # Fallback to hardcoded if not found
        initial_docs = [
            {
                "name": "system_boot_alert",
                "description": "Post the system booted message to telegram and slack",
                "condition": "event == 'system_boot'",
                "action": "send-alerts",
                "message": "Neo-Stack Booted"
            }
        ]
    
    for doc in initial_docs:
        existing_id = await redis_client.hget("docs:index", doc["name"])
        if not existing_id:
            new_id = await redis_client.incr("doc:counter")
            doc_id = str(new_id)
            doc["id"] = doc_id
            await redis_client.set(f"doc:{doc_id}", json.dumps(doc))
            await redis_client.hset("docs:index", doc["name"], doc_id)
            logger.info(f"Created initial document '{doc['name']}' with ID {doc_id}")
            
            # Fire alert if this is a boot-alert doc
            if doc.get("action") == "send-alerts" and ALERTS_AVAILABLE:
                params = doc.get("params", {})
                msg = params.get("message", "System booted")
                channels = params.get("channels", None)
                await send_alert(msg, channels)
                logger.info(f"Boot alert sent: {msg}")
        else:
            logger.info(f"Initial document '{doc['name']}' already exists with ID {existing_id}")

async def load_env_to_redis():
    env_path = os.getenv("ENV_FILE_PATH", ".env")
    if not os.path.exists(env_path):
        logger.warning(f"{env_path} file not found. Skipping boot-time load.")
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
        logger.info(f"Successfully loaded {len(config)} keys from {env_path} into Redis at boot.")
    except Exception as e:
        logger.error(f"Error loading configurations to Redis at boot: {e}")

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load env on startup
    await load_env_to_redis()
    # Load initial documents
    await load_initial_docs()
    yield
    # Clean up on shutdown
    await redis_client.close()

app = FastAPI(title="Configurator", lifespan=lifespan, docs_url="/swagger", redoc_url="/redoc")

class ConfigPayload(BaseModel):
    configs: Optional[Dict[str, str]] = None

@app.get("/load")
async def get_config():
    """
    Retrieves all configurations from Redis under config/messaging keys.
    """
    try:
        keys = await redis_client.keys("config/messaging:*")
        if not keys:
            return {"status": "success", "data": {}}
            
        values = await redis_client.mget(keys)
        config_data = {k.replace("config/messaging:", ""): v for k, v in zip(keys, values)}
        
        return {"status": "success", "data": config_data}
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/load")
async def load_config(payload: Optional[ConfigPayload] = None):
    """
    Reads .env or provided JSON payload and adds its content to Redis under config keys asynchronously.
    """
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
        # Load into Redis asynchronously
        async with redis_client.pipeline(transaction=True) as pipe:
            for key, value in config.items():
                if value is not None:
                    # Storing with a 'config/messaging:' prefix
                    pipe.set(f"config/messaging:{key}", str(value))
            await pipe.execute()
            
        return {
            "status": "success", 
            "message": "Configuration loaded successfully",
            "keys_loaded": list(config.keys())
        }
    except Exception as e:
        raise HTTPException(status_code=500, detail=str(e))

@app.post("/doc")
async def upsert_doc(doc: Dict[str, Any]):
    doc_id = doc.get("id")
    
    if not doc_id:
        # Create new document
        new_id = await redis_client.incr("doc:counter")
        doc_id = str(new_id)
        doc["id"] = doc_id
        
        await redis_client.set(f"doc:{doc_id}", json.dumps(doc))
        
        if "name" in doc and doc["name"]:
            await redis_client.hset("docs:index", doc["name"], doc_id)
            
        return {"id": doc_id, "status": "created", **doc}
    else:
        # Upsert document
        doc_id = str(doc_id)
        existing_doc_str = await redis_client.get(f"doc:{doc_id}")
        
        if existing_doc_str:
            existing_doc = json.loads(existing_doc_str)
        else:
            existing_doc = {"id": doc_id}
            
        old_name = existing_doc.get("name")
        
        # Merge new fields
        for k, v in doc.items():
            if k == "id":
                continue
            if v == "":
                existing_doc.pop(k, None)
            else:
                existing_doc[k] = v
                
        await redis_client.set(f"doc:{doc_id}", json.dumps(existing_doc))
        
        new_name = existing_doc.get("name")
        
        # Update index if name changed
        if old_name != new_name:
            if old_name:
                await redis_client.hdel("docs:index", old_name)
            if new_name:
                await redis_client.hset("docs:index", new_name, doc_id)
        elif new_name and not old_name:
            await redis_client.hset("docs:index", new_name, doc_id)
            
        return {"id": doc_id, "status": "updated", **existing_doc}

@app.get("/doc/{doc_id}")
async def get_doc(doc_id: str):
    doc_str = await redis_client.get(f"doc:{doc_id}")
    if not doc_str:
        raise HTTPException(status_code=404, detail="Document not found")
    return json.loads(doc_str)

@app.get("/docs")
async def list_docs():
    index = await redis_client.hgetall("docs:index")
    # index is {name: id}
    return [{"id": v, "name": k} for k, v in index.items()]

@app.delete("/doc/{doc_id}")
async def delete_doc(doc_id: str):
    doc_str = await redis_client.get(f"doc:{doc_id}")
    if not doc_str:
        raise HTTPException(status_code=404, detail="Document not found")
        
    doc = json.loads(doc_str)
    name = doc.get("name")
    
    await redis_client.delete(f"doc:{doc_id}")
    if name:
        await redis_client.hdel("docs:index", name)
        
    return {"status": "deleted", "id": doc_id}
