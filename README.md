# Rule Engine — Separation of Concerns Pattern

A microservices system demonstrating **clear separation of concerns**: a central **Configurator** manages rule CRUD operations and config stored in **Redis**, while independent microservices fetch and execute their own rules using **shared libraries**. Changes propagate in real-time via Redis Pub/Sub — no restarts, no polling.

---

## Architecture: Separation of Concerns

```
┌─────────────────────────────────────────────────────────────┐
│              Microservices Rule Engine                      │
│                                                             │
│  ┌─────────────────────────┐  ┌──────────────────────────┐  │
│  │     CONFIGURATOR        │  │   MICROSERVICE           │  │
│  │     (Port :8002)        │  │   (Port :8003, :8004...)│  │
│  │                         │  │                          │  │
│  │  Responsibility:        │  │  Responsibility:         │  │
│  │  • CRUD Rules           │  │  • Fetch own rules       │  │
│  │  • Manage Config        │  │  • Register actions      │  │
│  │  • Publish changes      │  │  • Execute rules         │  │
│  │                         │  │  • Subscribe to changes  │  │
│  └────────┬────────────────┘  └────────┬─────────────────┘  │
│           │                            │                    │
│           │ HTTP (boot)                │                    │
│           │ Publish                    │ Subscribe          │
│           │ rule:{service}:*           │ rules:{service}    │
│           │ config/*                   │ :changes           │
│           ▼                            ▼                    │
│  ┌───────────────────────────────────────────────────────┐  │
│  │           REDIS  (Port :6380)                         │  │
│  │                                                       │  │
│  │  Data Store:                                          │  │
│  │    rule:{service}:{name}     → full JSON rule         │  │
│  │    rules:{service}           → set of rule names      │  │
│  │    config/messaging:*        → .env config values     │  │
│  │    config/service/*          → service-specific cfg   │  │
│  │                                                       │  │
│  │  Pub/Sub Channels:                                    │  │
│  │    rules:{service}:changes   → real-time updates      │  │
│  │                                                       │  │
│  └───────────────────────────────────────────────────────┘  │
│                                                             │
│  ┌──────────────────┐    ┌───────────────────────────────┐  │
│  │ Redis Commander  │    │   Shared Code (outside MS)     │  │
│  │ (Port :8081 UI)  │    │                               │  │
│  └──────────────────┘    │   shared/                     │  │
│                          │   ├── alerts/   (Telegram,    │  │
│                          │   │              Slack libs)   │  │
│                          │   ├── actions/  (registry      │  │
│                          │   │              pattern)      │  │
│                          │   └── config/   (loader)       │  │
│                          │                               │  │
│                          └───────────────────────────────┘  │
└─────────────────────────────────────────────────────────────┘
```

---

## Separation of Concerns: Component Roles

### Configurator (Port :8002)
**Single Responsibility:** Rules and Config Management
Handles all CRUD operations on rules and configuration. Publishes changes to Redis, never executes rules.

| Endpoint | Purpose |
|---|---|
| `GET /rules/{service}` | List all rules for a service |
| `POST /rules/{service}` | Create a rule (published to Redis) |
| `PUT /rules/{service}/{name}` | Update a rule (published to Redis) |
| `DELETE /rules/{service}/{name}` | Delete a rule (published to Redis) |
| `GET /config` | Retrieve all config from Redis |
| `POST /config` | Load `.env` into Redis |

### Microservices (Port :8003+)
**Single Responsibility:** Rule Execution
Fetch their own rules, register actions, subscribe to changes, execute rules when events occur. Never directly manage other services' data.

| Operation | Purpose |
|---|---|
| Boot fetch | `GET /rules/{service}` from Configurator |
| Subscribe | Listen to `rules:{service}:changes` channel |
| Execute | Run rules when internal events trigger |
| Auto-update | In-memory cache syncs via Pub/Sub |

### Shared Libraries (`shared/`)
**Single Responsibility:** Reusable Utilities
Common code lives outside microservices and is imported into each service's container.

| Module | Purpose |
|---|---|
| `shared/alerts/` | Notification primitives (Telegram, Slack) |
| `shared/actions/` | Action registry pattern |
| `shared/config/` | Redis config loader |

### Storage & Messaging (Redis)
**Port :6380** — Data Store + Pub/Sub Broker
Microservices are **Redis-aware**: they react instantly to config/rule changes via subscriptions.

| Resource Type | Purpose |
|---|---|
| `rule:{service}:{name}` | Full JSON rule definition |
| `rules:{service}` | Set of rule names for a service |
| `config/messaging:*` | Bot tokens, channel names |
| `config/service/*` | Service-specific settings |
| `rules:{service}:changes` | Pub/Sub channel for rule updates |

---

## Rule Schema & Scope

Rules have a `service` field that determines their scope and execution:

### Microservice-Scoped Rules

Rules assigned to a specific service are **only executed by that service**:

```json
{
  "name": "high_value_fraud_check",
  "description": "Freeze account if transaction exceeds $50,000",
  "service": "payment-service",
  "trigger": { "event": "payment_processed" },
  "condition": "amount > 50000",
  "action": "freeze-account",
  "params": {
    "account_id": "ACC-001",
    "reason": "Transaction exceeds fraud threshold",
    "notify": true
  }
}
```

**Storage:** `rule:payment-service:high_value_fraud_check`
**Execution:** Only `payment-service` subscribes and executes this rule
**Use Case:** Domain-specific logic that belongs to one service

### Global Rules

Rules with `service: "*"` or `service: "global"` are **executed by all microservices**:

```json
{
  "name": "system_health_check",
  "description": "Alert if any service health check fails",
  "service": "*",
  "trigger": { "event": "health_check_failed" },
  "condition": "status == 'unhealthy'",
  "action": "send-alerts",
  "params": {
    "message": "Service health check failed",
    "channels": ["slack"]
  }
}
```

**Storage:** `rule:*:system_health_check` or `rule:global:system_health_check`
**Execution:** **All microservices** subscribe to `rules:*:changes` and execute
**Use Case:** Cross-cutting concerns (monitoring, logging, security alerts)

### Rule Field Reference

| Field | Description |
|---|---|
| `service` | Scope: specific service name (e.g., `"payment-service"`) or `"*"` / `"global"` for all services |
| `trigger.event` | Event type that activates this rule |
| `condition` | Python expression evaluated against event context |
| `action` | Registered action name to call |
| `params` | Arguments passed to the action |

### Scope Distribution in Redis

```
# Microservice-scoped rules
rule:payment-service:high_value_fraud_check  → only payment-service executes
rule:order-service:order_failed_alert        → only order-service executes

# Global rules (executed by all services)
rule:*:system_health_check                   → all services execute
rule:global:compliance_audit                 → all services execute

# Rule subscriptions
rules:payment-service:changes  → only payment-service listens
rules:*:changes                → all services listen
rules:global:changes           → all services listen
```

---

## Configurator API: Full CRUD Control

The Configurator exposes a clean REST API for **complete rule and config management**:

### Rules CRUD Endpoints

```
GET    /rules/{service}              Read: List all rules for a service
GET    /rules/{service}/{name}       Read: Fetch a specific rule
POST   /rules/{service}              Create: Add a new rule
PUT    /rules/{service}/{name}       Update: Modify a rule
DELETE /rules/{service}/{name}       Delete: Remove a rule
```

### Config Management Endpoints

```
GET    /config                       Read: All config values from Redis
POST   /config                       Create: Load .env into Redis
```

### API Documentation

```
GET    /swagger                      Interactive Swagger/OpenAPI docs
```

### Example: Create Rules via CRUD

#### Microservice-Scoped Rule (Single Service)

```bash
# CREATE a rule for payment-service only
curl -X POST http://localhost:8002/rules/payment-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "high_value_alert",
    "service": "payment-service",
    "trigger": {"event": "payment_processed"},
    "condition": "amount > 50000",
    "action": "send-alerts",
    "params": {
      "message": "High-value transaction detected",
      "channels": ["slack", "telegram"]
    }
  }'

# READ the rule back
curl http://localhost:8002/rules/payment-service/high_value_alert

# UPDATE (modify) the rule
curl -X PUT http://localhost:8002/rules/payment-service/high_value_alert \
  -H "Content-Type: application/json" \
  -d '{"params": {"message": "Threshold increased to $100k"}}'

# DELETE the rule
curl -X DELETE http://localhost:8002/rules/payment-service/high_value_alert
```

#### Global Rule (All Services)

```bash
# CREATE a global rule that ALL microservices execute
curl -X POST http://localhost:8002/rules/\* \
  -H "Content-Type: application/json" \
  -d '{
    "name": "system_health_check",
    "service": "*",
    "trigger": {"event": "health_check_failed"},
    "condition": "status == \"unhealthy\"",
    "action": "send-alerts",
    "params": {
      "message": "Service unhealthy: check logs",
      "channels": ["slack"]
    }
  }'

# READ all global rules
curl http://localhost:8002/rules/\*

# UPDATE global rule
curl -X PUT http://localhost:8002/rules/\*/system_health_check \
  -H "Content-Type: application/json" \
  -d '{"params": {"channels": ["slack", "telegram"]}}'

# DELETE global rule
curl -X DELETE http://localhost:8002/rules/\*/system_health_check
```

**Each CRUD operation automatically publishes to Redis Pub/Sub:**
- Microservice-scoped rules → published to `rules:{service}:changes`
- Global rules → published to `rules:*:changes` (all services listen)

---

## Redis Key Structure

```
rule:payment-service:high_value_fraud_check  →  JSON rule
rules:payment-service                        →  {"high_value_fraud_check", "payment_boot_alert", ...}

config/messaging:BOT_TOKEN                   →  value
config/messaging:SLACK_CHANNEL               →  value
```

---

## Real-Time Awareness: How Microservices React to Changes

### Flow: Rule Change → Instant Propagation

1. **Configurator** receives rule create/update/delete request
2. **Configurator** persists to Redis and publishes full rule to appropriate channel(s):
   - Service-scoped rule → `rules:{service}:changes`
   - Global rule → `rules:*:changes`
3. **Redis Pub/Sub** broadcasts message to all subscribers of that channel
4. **Microservices** subscribed to that channel receive message and update in-memory cache
5. **Future executions** use the new rule immediately

```
# Service-scoped rule change
channel: rules:payment-service:changes
message: {
  "event": "rule_created|rule_updated|rule_deleted",
  "service": "payment-service",
  "rule": {...full rule object...}
}

# Global rule change
channel: rules:*:changes
message: {
  "event": "rule_created|rule_updated|rule_deleted",
  "service": "*",
  "rule": {...full rule object...}
}
```

### Microservice Awareness Logic

Each microservice subscribes to **two channels** and patches in-memory cache:

```python
# Subscribe to both channels
await redis.subscribe("rules:{service}:changes")
await redis.subscribe("rules:*:changes")

# Handle updates
if event == "rule_created":
    _rules_cache.append(rule)
elif event == "rule_updated":
    _rules_cache = [rule if r["name"] == rule["name"] else r for r in _rules_cache]
elif event == "rule_deleted":
    _rules_cache = [r for r in _rules_cache if r["name"] != rule["name"]]
```

**Scope-aware execution:** When an event occurs, the service executes **all matching rules** from both its service-scoped cache and the global cache.

**No HTTP callback needed.** No polling. No restart. **Result:** Changes live in ~1ms, and are distributed by scope.

### Why Redis Pub/Sub for Change Notification?

| Pattern | Latency | Requires HTTP | Pros | Cons |
|---|---|---|---|---|
| Short polling | = interval | Yes | Simple | Wastes resources |
| Long polling | ~ms | Yes | Real-time-ish | Holds connections |
| SSE | ~ms | Yes | Browser-friendly | HTTP overhead |
| WebSocket | ~ms | No | Full duplex | Overkill for one-way |
| **Redis Pub/Sub** | **~1ms** | **No** | **Efficient, decoupled** | Requires Redis |

The TCP socket stays open for the service lifetime. OS suspends the coroutine at kernel `recv()` — **zero CPU while idle**. asyncio wakes instantly when bytes arrive.

### Why Redis Pub/Sub over alternatives?

| Pattern | Latency | HTTP | Notes |
|---|---|---|---|
| Short polling | = interval | Yes | Wastes resources |
| Long polling | ~ms (when msg arrives) | Yes | Configurator holds open connections |
| SSE | ~ms | Yes | Good for browsers, not backends |
| WebSocket | ~ms | No (TCP) | Bidirectional overkill for backend→backend |
| **Redis Pub/Sub** | **~1ms** | **No (TCP)** | **Reuses existing infra, truly decoupled** |

The TCP socket to Redis stays open for the lifetime of the service. The OS suspends the coroutine at the kernel `recv()` call — zero CPU while idle. asyncio wakes it the instant bytes arrive.

---

## Shared Code: Outside Microservices, Inside Containers

All microservices import common utilities from a `shared/` directory. **This code lives outside individual microservices** and is copied into each container at build time, ensuring consistency and DRY principles.

### `shared/alerts/` — Notification Primitives

Low-level, reusable notification API. Any microservice imports and uses:

```python
from alerts.client import send_alert

# Any service can send alerts anywhere
await send_alert("Payment processed", channels=["telegram", "slack"])
```

| Module | Exports |
|---|---|
| `telegram.py` | `send_telegram(token, chat_id, message)` |
| `slack.py` | `send_slack(token, channel, message)` |
| `client.py` | `send_alert(message, channels=[...])` — convenience wrapper |

**Location:** `/shared/alerts/` → Copied to all microservice containers

### `shared/actions/` — Action Registry (Service-Specific)

A pattern for microservices to **register their own actions**, then execute them by name during rule execution.

```python
from actions.registry import register, execute

# In your microservice startup
@register("freeze-account")
async def freeze_handler(account_id: str, reason: str, **kwargs):
    # Your service-specific logic
    return await db.accounts.update(account_id, {"status": "frozen"})

# Later, when a rule executes
result = await execute("freeze-account", {
    "account_id": "ACC-001",
    "reason": "Fraud detected"
})
```

**Location:** `/shared/actions/` → Provides registry infrastructure, each service registers own handlers

### `shared/config/` — Environment & Config Loader

Loads Redis config keys into process environment for easy access:

```python
from config.loader import load_redis_config

# Load all config/service:payment-* keys into os.environ
await load_redis_config(namespace="service:payment")
```

**Location:** `/shared/config/` → Helps all services access Redis-stored settings

---

## Adding a New Microservice: The Pattern

### Setup Steps

1. **Create directory** `your-service/` with `main.py`
   - Copy `payment-service/main.py` as template
   - Set `SERVICE_NAME = "your-service"`

2. **Register service-specific actions** in `main.py`:
   ```python
   from actions.registry import register

   @register("your-action")
   async def your_handler(param1: str, **kwargs):
       # Your service's custom logic
       return {"status": "done"}
   ```

3. **Dockerfile**:
   ```dockerfile
   FROM python:3.11-slim
   WORKDIR /app
   COPY shared/ /app/shared
   COPY your-service/requirements.txt .
   RUN pip install --no-cache-dir -r requirements.txt
   COPY your-service/ .
   CMD ["uvicorn", "main:app", "--host", "0.0.0.0", "--port", "8000"]
   ```

   **Build with your registry prefix:**
   ```bash
   # Local (default)
   docker build -t research/your-service:latest -f your-service/Dockerfile .

   # ECR
   docker build -t 123456789.dkr.ecr.us-east-1.amazonaws.com/your-service:latest -f your-service/Dockerfile .

   # DockerHub
   docker build -t yourname/your-service:latest -f your-service/Dockerfile .
   ```

4. **docker-compose.yml** entry (update image tag to match your registry):
   ```yaml
   your-service:
     build:
       context: .
       dockerfile: your-service/Dockerfile
     ports:
       - "8004:8000"
     environment:
       - SERVICE_NAME=your-service
       - CONFIGURATOR_URL=http://configurator:8002
       - REDIS_URL=redis://redis:6379
   ```

5. **Create rules** via Configurator API:
   ```bash
   POST http://localhost:8002/rules/your-service
   ```

### Lifecycle: Boot & Real-Time Awareness

#### Bootstrap Phase (Service Startup)

**On service startup:**
1. Service fetches **service-scoped rules**: `GET /rules/your-service` from Configurator
2. Service fetches **global rules**: `GET /rules/*` from Configurator
3. Service **caches both rule sets in memory**
4. Service **executes all rules with `event == "system_boot"`** — a **global event** that triggers:
   - Service-scoped boot rules (e.g., `service: "your-service"`)
   - Global boot rules (e.g., `service: "*"`)
   - This is the **synchronization point** where all services initialize with centralized config
5. Service **subscribes to two Pub/Sub channels**:
   - `rules:your-service:changes` — for service-specific rule updates
   - `rules:*:changes` — for global rule updates

**Boot Example:**
```json
{
  "name": "notify_service_started",
  "service": "*",
  "trigger": { "event": "system_boot" },
  "condition": "true",
  "action": "send-alerts",
  "params": {
    "message": "Service {SERVICE_NAME} booted successfully",
    "channels": ["slack"]
  }
}
```
Every microservice executes this rule on startup, creating **decentralized yet coordinated boot behavior**.

#### Runtime Phase (Ongoing Operation)

- When event `X` occurs internally, service executes **all rules** (both service-scoped and global) matching `trigger.event == X`
- When rule changes publish to either channel, service patches in-memory cache instantly
- Global rules can trigger on any microservice; service rules only on their own service
- No HTTP polling, no restarts needed

**Microservice is "aware"** of both its own and global configuration changes in real-time.

---

## Boot & Run

> **📦 Docker Images:** All images are prefixed with `research/` (local images). Change this according to your preference:
> - **Local:** `research/configurator:latest` (as-is)
> - **ECR:** `123456789.dkr.ecr.us-east-1.amazonaws.com/configurator:latest`
> - **DockerHub:** `yourname/configurator:latest`
>
> Update the prefix in build commands below and in `docker-compose.yml` accordingly.

```bash
# Build all images (replace 'research' with your registry prefix)
docker build -t research/configurator:latest -f configurator/Dockerfile .
docker build -t research/payment-service:latest -f payment-service/Dockerfile .

# Start full stack
docker compose up -d

# View logs
docker logs aletrs-telegram-slack-payment-service-1 -f

# Inspect Redis
redis-cli -h localhost -p 6380 KEYS "*"
# or open http://localhost:8081
```

---

## Managing Rules: Complete CRUD Guide

Once the stack is running, manage rules via the Configurator API:

### CREATE a Rule

#### Service-Scoped Rule
```bash
curl -X POST http://localhost:8002/rules/payment-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "high_value_transaction_alert",
    "description": "Alert on high-value transactions",
    "trigger": {"event": "payment_processed"},
    "condition": "amount > 50000",
    "action": "send-alerts",
    "params": {
      "message": "⚠️ High-value transaction detected: ${amount}",
      "channels": ["slack", "telegram"]
    }
  }'
```

#### Global Rule (executes on ALL services)
```bash
curl -X POST http://localhost:8002/rules/\* \
  -H "Content-Type: application/json" \
  -d '{
    "name": "system_health_monitor",
    "service": "*",
    "description": "Monitor health across all services",
    "trigger": {"event": "health_check_failed"},
    "condition": "status == \"unhealthy\"",
    "action": "send-alerts",
    "params": {
      "message": "🚨 Service health check failed",
      "channels": ["slack"]
    }
  }'
```

### READ Rules

#### List all rules for a service
```bash
curl http://localhost:8002/rules/payment-service | jq .
```

#### Get a specific rule
```bash
curl http://localhost:8002/rules/payment-service/high_value_transaction_alert | jq .
```

#### List global rules
```bash
curl http://localhost:8002/rules/\* | jq .
```

### UPDATE a Rule

Modify an existing rule (merge fields):

```bash
curl -X PUT http://localhost:8002/rules/payment-service/high_value_transaction_alert \
  -H "Content-Type: application/json" \
  -d '{
    "condition": "amount > 100000",
    "params": {
      "message": "⚠️ Very high-value transaction: ${amount}",
      "channels": ["slack", "telegram", "email"]
    }
  }'
```

### DELETE a Rule

Remove a rule (no longer executes):

```bash
curl -X DELETE http://localhost:8002/rules/payment-service/high_value_transaction_alert
```

### Verify Rules Are Working

#### Check logs
```bash
# See rule execution
docker logs aletrs-telegram-slack-payment-service-1 -f | grep "Rule\|executed"

# See real-time Pub/Sub updates
docker logs aletrs-telegram-slack-payment-service-1 -f | grep "Rule change received"
```

#### Manually trigger an event
```bash
curl -X POST http://localhost:8003/run-rules \
  -H "Content-Type: application/json" \
  -d '{
    "event": "payment_processed",
    "context": {"amount": 75000}
  }'
```

#### Check Redis storage
```bash
# View all payment-service rules
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 KEYS "rule:payment-service:*"

# View a specific rule
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 GET "rule:payment-service:high_value_transaction_alert" | jq .

# View global rules
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 KEYS "rule:*:*"
```

#### Check Pub/Sub channels
```bash
# Verify services are listening
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 PUBSUB CHANNELS
```

### Interactive API Documentation

Open the Swagger UI for interactive testing:
```
http://localhost:8002/swagger
```

---

## Configuration Management: Stored in Redis

### Where Config Lives

All configuration is stored in **Redis**, not in individual service containers:

```
Redis Keys:
  config/messaging:BOT_TOKEN        → telegram bot token
  config/messaging:SLACK_ACCESS_KEY → slack bot token
  config/messaging:SLACK_CHANNEL    → slack channel name
  config/service:payment:*          → payment-service specific settings
  config/service:your-service:*     → your-service specific settings
```

### How Config Gets Into Redis

1. **`.env` file** contains local secrets and config
2. **Configurator** reads `.env` on boot via `POST /config`
3. **Configurator** loads all values into Redis with `config/` prefix
4. **Microservices** read from Redis at runtime, not from `.env`

### Usage in Code

Microservices access config using shared utilities:

```python
import os
from config.loader import load_redis_config

# Load all config/messaging:* keys into os.environ
await load_redis_config(namespace="messaging")

# Now use via environment
bot_token = os.getenv("BOT_TOKEN")
slack_channel = os.getenv("SLACK_CHANNEL")
```

Or directly from Redis:

```python
from shared.config import get_config

slack_token = await get_config("messaging:SLACK_ACCESS_KEY")
```

### `.env` Example

```
BOT_TOKEN=<telegram-bot-token>
APPROVED_USERS=<telegram-chat-id>
SLACK_ACCESS_KEY=<slack-bot-token>
SLACK_CHANNEL=<slack-channel-name>
```

**Key Pattern:** Config is centralized in Redis, pulled by all services — **single source of truth for all microservices**.

---

## Author

**Mahesh Vaidya** — Sovereign Engineer
Bengaluru, India

- **LinkedIn:** https://www.linkedin.com/in/gitbangalore/
- **Email:** mahesh.vaidya@awanipro.com | forvaidya@gmail.com

See [AUTHOR.md](./AUTHOR.md) for more details.
