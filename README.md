# Alerts — Telegram & Slack Rule Engine

A microservices system where rules are managed centrally and each service executes its own rules using shared libraries. Rule changes propagate in real-time via Redis Pub/Sub — no restarts, no polling.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────┐
│                        Stack                                │
│                                                             │
│  ┌─────────────────┐        ┌──────────────────────────┐   │
│  │   Configurator  │        │     Payment Service       │   │
│  │  :8002          │        │  :8003                    │   │
│  │                 │        │                           │   │
│  │  CRUD Rules     │──────► │  Fetches own rules        │   │
│  │  Manage Config  │  HTTP  │  Registers actions        │   │
│  │                 │  boot  │  Executes rules on events │   │
│  └────────┬────────┘        └───────────┬───────────────┘   │
│           │ publish                     │ subscribe          │
│           ▼                             ▼                    │
│  ┌─────────────────────────────────────────────────────┐    │
│  │                     Redis :6380                      │    │
│  │  rule:{service}:{name}  →  full JSON rule            │    │
│  │  rules:{service}        →  set of rule names         │    │
│  │  config/messaging:*     →  .env config values        │    │
│  │  channel: rules:{service}:changes  →  pub/sub        │    │
│  └─────────────────────────────────────────────────────┘    │
│                                                             │
│  ┌─────────────────┐    ┌───────────────────────────────┐   │
│  │  Redis Commander│    │       shared/                  │   │
│  │  :8081 (UI)     │    │  alerts/  → Telegram, Slack   │   │
│  └─────────────────┘    │  actions/ → registry pattern  │   │
│                         └───────────────────────────────┘   │
└─────────────────────────────────────────────────────────────┘
```

---

## Services

| Service | Port | Purpose |
|---|---|---|
| `configurator` | 8002 | Rules CRUD + Config management |
| `payment-service` | 8003 | Example microservice with `/health` |
| `redis` | 6380 | Data store + Pub/Sub broker |
| `redis-commander` | 8081 | Redis UI |

---

## Rule Schema

Rules are stored per-service and tagged with a `service` field:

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

| Field | Description |
|---|---|
| `service` | Which microservice owns and executes this rule |
| `trigger.event` | Event type that activates this rule |
| `condition` | Python expression evaluated against event context |
| `action` | Registered action name to call |
| `params` | Arguments passed to the action |

---

## Configurator API

```
GET    /rules/{service}         List all rules for a service
GET    /rules/{service}/{name}  Get a specific rule
POST   /rules/{service}         Create a rule
PUT    /rules/{service}/{name}  Update/merge a rule
DELETE /rules/{service}/{name}  Delete a rule

GET    /config                  Get all config values from Redis
POST   /config                  Load .env into Redis

GET    /swagger                 Interactive API docs
```

### Example: Create a rule

```bash
curl -X POST http://localhost:8002/rules/payment-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "payment_failed_alert",
    "trigger": {"event": "payment_failed"},
    "condition": "event == '\''payment_failed'\'' and amount > 1000",
    "action": "send-alerts",
    "params": {"message": "Payment failed for high-value transaction", "channels": ["slack"]}
  }'
```

---

## Redis Key Structure

```
rule:payment-service:high_value_fraud_check  →  JSON rule
rules:payment-service                        →  {"high_value_fraud_check", "payment_boot_alert", ...}

config/messaging:BOT_TOKEN                   →  value
config/messaging:SLACK_CHANNEL               →  value
```

---

## Real-Time Rule Propagation (Redis Pub/Sub)

When a rule is created, updated, or deleted, the configurator **publishes the full rule** to a Redis channel:

```
channel: rules:{service}:changes
message: {"event": "rule_created", "service": "payment-service", "rule": {...}}
```

Each microservice subscribes to its own channel and **patches its in-memory cache directly** — no HTTP call back needed:

```python
if event == "rule_created":  _rules_cache.append(rule)
if event == "rule_updated":  _rules_cache = [rule if r["name"] == rule["name"] else r ...]
if event == "rule_deleted":  _rules_cache = [r for r if r["name"] != rule["name"]]
```

**Result:** Rule changes are live within ~1ms, zero restarts, zero polling.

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

## Shared Libraries

### `shared/alerts/`
Low-level notification primitives — any microservice can import:

```python
from alerts.client import send_alert
await send_alert("System booted", channels=["telegram", "slack"])
```

| Module | Function |
|---|---|
| `telegram.py` | `send_telegram(token, chat_id, message)` |
| `slack.py` | `send_slack(token, channel, message)` |
| `client.py` | `send_alert(message, channels)` — convenience wrapper |

### `shared/actions/`
Action registry — each microservice registers its own handlers:

```python
from actions.registry import register, execute

@register("send-alerts")
async def my_handler(message: str, channels=None, **kwargs):
    return await send_alert(message, channels)

# Execute by name (used by rule engine)
result = await execute("send-alerts", {"message": "hello", "channels": ["slack"]})
```

---

## Adding a New Microservice

1. **Create `your-service/main.py`** — copy `payment-service/main.py` as template
2. **Set `SERVICE_NAME = "your-service"`**
3. **Register actions** using `@register("action-name")`
4. **Dockerfile** — `COPY shared/alerts /app/alerts` + `COPY shared/actions /app/actions`
5. **Add to `docker-compose.yml`** with `CONFIGURATOR_URL=http://configurator:8000`
6. **Create rules** via `POST /rules/your-service`

On boot, your service:
1. Fetches its rules from configurator (`GET /rules/your-service`)
2. Executes rules matching `event == "system_boot"`
3. Subscribes to `rules:your-service:changes` on Redis
4. Auto-applies all future rule changes in real-time

---

## Boot & Run

```bash
# Build all images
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

## Environment Variables (`.env`)

```
BOT_TOKEN=<telegram-bot-token>
APPROVED_USERS=<telegram-chat-id>
SLACK_ACCESS_KEY=<slack-bot-token>
SLACK_CHANNEL=<slack-channel-name>
```

Loaded into Redis as `config/messaging:*` on configurator boot, and into `os.environ` via `load_dotenv()` so shared libs can use `os.getenv()` directly.
