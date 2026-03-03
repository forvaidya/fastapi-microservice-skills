# Microservice Skill: Rule-Based Distributed System

**Version:** 1.0
**Pattern:** Separation of Concerns with Redis-backed Rule Engine
**Languages:** Python (FastAPI, asyncio)
**Use Case:** Build event-driven microservices with centralized rule management

---

## Overview

This skill teaches Claude Code to scaffold and work with a **microservice architecture** where:
- **Configurator** manages rules/config (CRUD) via REST API
- **Microservices** fetch and execute rules independently
- **Redis** stores rules and config, broadcasts changes via Pub/Sub
- **Shared libraries** (outside microservices) provide common utilities

### Key Pattern
**Separation of Concerns:**
- Rules management ≠ Rule execution
- Config centralized ≠ Config pushed (pull model)
- Global rules (service: "*") execute on ALL services
- Service-scoped rules (service: "my-service") execute on one service

---

## Architecture at a Glance

```
┌─────────────────────────────────────────────┐
│         CONFIGURATOR (Port :8002)           │
│  • CRUD Rules                               │
│  • Manage Config                            │
│  • Publish changes to Redis Pub/Sub          │
└──────────────┬──────────────────────────────┘
               │
     ┌─────────┴──────────────┐
     │                        │
┌────▼──────────┐    ┌────────▼──────────┐
│ SERVICE-A     │    │ SERVICE-B         │
│ :8003         │    │ :8004             │
│               │    │                   │
│ • Fetch rules │    │ • Fetch rules     │
│ • Execute     │    │ • Execute         │
│ • Subscribe   │    │ • Subscribe       │
└────┬──────────┘    └────────┬──────────┘
     │                        │
     └─────────────┬──────────┘
                   │
          ┌────────▼─────────────┐
          │   REDIS (Port 6379)  │
          │                      │
          │ Rules:              │
          │ • rule:A:*          │
          │ • rule:B:*          │
          │ • rule:*:global_*   │
          │                      │
          │ Pub/Sub Channels:   │
          │ • rules:A:changes   │
          │ • rules:B:changes   │
          │ • rules:*:changes   │
          │                      │
          │ Config:             │
          │ • config/messaging:*│
          │ • config/service:*  │
          └──────────────────────┘
```

---

## File Structure

Each microservice follows this template:

```
my-service/
├── main.py                 # Service bootstrap + endpoints
├── Dockerfile              # Multi-stage build
└── requirements.txt        # Python dependencies

shared/
├── alerts/                 # Notification primitives
│   ├── telegram.py
│   ├── slack.py
│   └── client.py
├── actions/                # Action registry pattern
│   └── registry.py
└── config/                 # Config loader
    └── loader.py

configurator/
├── main.py                 # Rule/Config CRUD API
├── Dockerfile
└── requirements.txt

docker-compose.yml         # Stack orchestration
.env                       # Secrets (Slack/Telegram tokens)
default-rule.json          # Seed rules
```

---

## Rule Schema

```json
{
  "name": "rule_name",
  "service": "my-service",           // or "*" for global
  "trigger": { "event": "event_name" },
  "condition": "amount > 1000",       // Python expression
  "action": "action_name",            // registered action
  "params": { "key": "value" }
}
```

**Fields:**
- `service`: `"my-service"` (single service) or `"*"` (all services)
- `trigger.event`: Event that activates rule (e.g., `"payment_processed"`, `"system_boot"`)
- `condition`: Python expression—evaluated with event context
- `action`: Action registry name (must be registered by service)
- `params`: Arguments passed to action handler

---

## Global vs Service-Scoped Rules

### Global Rules (service: "*")
- Execute on **ALL microservices**
- Use for cross-cutting concerns: monitoring, security alerts, compliance
- Published to `rules:*:changes` channel
- Example:
  ```json
  {
    "name": "health_check_alert",
    "service": "*",
    "trigger": { "event": "health_check_failed" },
    "condition": "status == 'unhealthy'",
    "action": "send-alerts",
    "params": { "channels": ["slack"] }
  }
  ```

### Service-Scoped Rules (service: "my-service")
- Execute only on that service
- Use for domain-specific logic
- Published to `rules:{service}:changes` channel
- Example:
  ```json
  {
    "name": "fraud_check",
    "service": "payment-service",
    "trigger": { "event": "payment_processed" },
    "condition": "amount > 50000",
    "action": "freeze-account",
    "params": { "reason": "High-value transaction" }
  }
  ```

---

## Microservice Lifecycle

### Boot Phase
1. Service starts
2. Fetches service-scoped rules: `GET /configurator/rules/{SERVICE_NAME}`
3. Fetches global rules: `GET /configurator/rules/*`
4. Caches both rule sets in memory
5. Executes rules with `trigger.event == "system_boot"`
6. Subscribes to two Pub/Sub channels:
   - `rules:{SERVICE_NAME}:changes` (service-scoped updates)
   - `rules:*:changes` (global updates)

### Runtime Phase
- When event `X` occurs, service executes all rules matching `trigger.event == X` (both scopes)
- Pub/Sub updates patch in-memory cache in real-time (~1ms latency)
- No HTTP polling, no restarts

### Shutdown Phase
- Executes rules with `trigger.event == "system_shutdown"`
- Closes Redis connections

---

## Creating a New Microservice

### Step 1: Generate Boilerplate
```bash
# Use the scaffold script (see below)
./scaffold-microservice.sh my-service 8004
```

### Step 2: Register Actions
In `my-service/main.py`:
```python
from actions.registry import register

@register("my-action")
async def my_action_handler(param1: str, **kwargs):
    # Your logic
    return {"status": "done"}
```

### Step 3: Create Docker Image
```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Copy shared code (outside microservice)
COPY shared/alerts /app/alerts
COPY shared/actions /app/actions
COPY shared/config /app/config

# Copy service-specific code
COPY my-service/requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt
COPY my-service/ .

CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
```

### Step 4: Add to docker-compose.yml
```yaml
my-service:
  build:
    context: .
    dockerfile: my-service/Dockerfile
  ports:
    - "8004:8000"
  environment:
    - SERVICE_NAME=my-service
    - CONFIGURATOR_URL=http://configurator:8002
    - REDIS_HOST=redis
    - REDIS_PORT=6379
  depends_on:
    - configurator
    - redis
```

### Step 5: Create Rules
```bash
# Service-scoped rule
curl -X POST http://localhost:8002/rules/my-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my_rule",
    "trigger": {"event": "my_event"},
    "condition": "amount > 100",
    "action": "my-action",
    "params": {"key": "value"}
  }'

# Global rule
curl -X POST http://localhost:8002/rules/* \
  -H "Content-Type: application/json" \
  -d '{
    "name": "global_rule",
    "service": "*",
    "trigger": {"event": "health_check_failed"},
    "condition": "status == \"unhealthy\"",
    "action": "send-alerts",
    "params": {"channels": ["slack"]}
  }'
```

---

## API Reference

### Configurator Endpoints

#### Rules CRUD
```
GET    /rules/{service}              List all rules for service
GET    /rules/{service}/{name}       Get specific rule
POST   /rules/{service}              Create rule
PUT    /rules/{service}/{name}       Update rule
DELETE /rules/{service}/{name}       Delete rule
```

#### Config Management
```
GET    /config                       Get all config from Redis
POST   /config                       Load .env into Redis
```

#### Documentation
```
GET    /swagger                      Interactive API docs
```

### Microservice Endpoints (Template)

```
GET    /health                       Service health check
POST   /run-rules                    Manually trigger rule evaluation
```

Example:
```bash
curl -X POST http://localhost:8003/run-rules \
  -H "Content-Type: application/json" \
  -d '{"event": "payment_processed", "context": {"amount": 5000}}'
```

---

## Redis Structure

### Rule Storage
```
rule:{service}:{name}              → full JSON rule
rules:{service}                    → set of rule names

Examples:
rule:payment-service:fraud_check   → JSON
rule:*:health_alert                → JSON
rules:payment-service              → {"fraud_check", "boot_alert", ...}
rules:*                            → {"health_alert", ...}
```

### Config Storage
```
config/messaging:{KEY}             → config value
config/service:{service}:{KEY}     → service-specific config

Examples:
config/messaging:SLACK_TOKEN       → "xoxb-..."
config/service:payment:DB_URL      → "postgres://..."
```

### Pub/Sub Channels
```
rules:{service}:changes            → service rule updates
rules:*:changes                    → global rule updates
```

---

## Shared Libraries

### shared/alerts/
Notification primitives for any microservice:
```python
from alerts.client import send_alert

await send_alert(
    "Alert message",
    channels=["slack", "telegram"]
)
```

**Exports:**
- `send_alert(message, channels)` — convenience wrapper
- `send_slack(token, channel, message)`
- `send_telegram(token, chat_id, message)`

### shared/actions/
Action registry for service-specific handlers:
```python
from actions.registry import register, execute

# Register (in service startup)
@register("my-action")
async def handler(param1, **kwargs):
    return {"result": "..."}

# Execute (used by rule engine)
result = await execute("my-action", {"param1": "value"})
```

### shared/config/
Config loader for Redis-backed settings:
```python
from config.loader import load_redis_config

await load_redis_config(namespace="messaging")
# Now os.getenv("SLACK_TOKEN") works
```

---

## When to Use This Pattern

### ✅ Good Fit
- Event-driven systems with dynamic rules
- Microservices that need independent deployments
- Cross-cutting concerns (monitoring, security, compliance)
- Rule changes without restarts
- Centralized config management

### ❌ Not a Good Fit
- Simple CRUD apps (use standard REST + DB)
- Strongly coupled systems (use monolith)
- Real-time gaming (latency-sensitive)
- Batch processing (use message queues)

---

## Verification Checklist

- [ ] Configurator starts and serves Swagger docs
- [ ] Redis stores rules and config
- [ ] Microservice fetches both service and global rules on boot
- [ ] Microservice subscribes to both Pub/Sub channels
- [ ] Service-scoped rules execute only on that service
- [ ] Global rules (service: "*") execute on all services
- [ ] Rule changes propagate via Pub/Sub in real-time
- [ ] System boot event triggers all boot rules
- [ ] Shared actions execute correctly
- [ ] Alerts send to Slack/Telegram

---

## Troubleshooting

### "Rule not executing"
1. Check condition syntax (must be valid Python expression)
2. Verify event name matches exactly
3. Check logs: `docker logs <service>`
4. Manually trigger: `POST /run-rules`

### "Global rule not received"
1. Verify service subscribed to `rules:*:changes`
2. Check Redis Pub/Sub: `redis-cli PUBSUB CHANNELS`
3. Verify rule created with `service: "*"` (not `"global"`)

### "Config not loading"
1. Verify `.env` exists in configurator directory
2. Call `POST /config` to reload
3. Check Redis: `redis-cli KEYS "config/*"`

---

## References

- **Pattern:** Separation of Concerns + Event-Driven Architecture
- **Tech Stack:** FastAPI, Redis, asyncio, Docker
- **Related:** CQRS, Saga Pattern, Event Sourcing
