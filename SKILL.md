# Microservice Rule Engine Skill

## Name
`microservice-rule-engine`

## Description
Claude Code skill for building and scaffolding **event-driven microservices** with centralized rule management via Redis Pub/Sub.

This skill teaches Claude Code to:
- Understand the architecture pattern (Configurator + Microservices + Redis)
- Scaffold new microservices from templates
- Create and manage rules (both global and service-scoped)
- Verify rule execution and Pub/Sub propagation
- Troubleshoot rule engine issues

## Keywords
- Microservices
- Rule Engine
- Redis Pub/Sub
- Event-Driven
- FastAPI
- Separation of Concerns
- CRUD Operations
- Real-Time Updates

## Pattern Recognition

Claude Code will activate this skill when you:

### 1. Ask About the Architecture
```
"Explain the microservice architecture in this project"
"What is the separation of concerns pattern here?"
"How do rules propagate through the system?"
"Why Redis Pub/Sub and not polling?"
```

### 2. Create New Microservices
```
"Create a new microservice called order-service"
"Scaffold a notification-service on port 8005"
"Add a fraud-detection service"
```

### 3. Manage Rules
```
"Create a global rule that monitors all services"
"Add a service-scoped rule for payment-service"
"List all rules in Redis"
"Test a rule by triggering an event"
```

### 4. Troubleshoot
```
"Why isn't this global rule executing?"
"How do I verify microservices are subscribed to Pub/Sub?"
"Check if the rule condition is valid"
```

### 5. Verify Deployment
```
"Rebuild and test the system"
"Verify global rules work across all services"
"Check Redis storage and Pub/Sub channels"
```

## Quick Start

### Generate a New Microservice
```bash
./scaffold-microservice.sh my-service 8004
```

This creates:
- `my-service/main.py` — FastAPI app with rule engine
- `my-service/requirements.txt` — dependencies
- `my-service/Dockerfile` — container image
- `my-service/docker-compose-entry.yml` — stack config snippet

### Add to docker-compose.yml
Copy the docker-compose entry and run:
```bash
docker compose up -d
```

### Create a Service Rule
```bash
curl -X POST http://localhost:8002/rules/my-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my_rule",
    "trigger": {"event": "my_event"},
    "condition": "amount > 100",
    "action": "log",
    "params": {"message": "Rule triggered!"}
  }'
```

### Create a Global Rule
```bash
curl -X POST http://localhost:8002/rules/\* \
  -H "Content-Type: application/json" \
  -d '{
    "name": "global_alert",
    "service": "*",
    "trigger": {"event": "health_check_failed"},
    "condition": "status == \"unhealthy\"",
    "action": "send-alerts",
    "params": {"channels": ["slack"]}
  }'
```

## File Reference

| File | Purpose |
|---|---|
| `MICROSERVICE_SKILL.md` | Complete architecture documentation |
| `scaffold-microservice.sh` | Scaffold new microservices |
| `configurator/main.py` | Rule/Config CRUD API |
| `payment-service/main.py` | Example microservice |
| `shared/alerts/` | Notification library |
| `shared/actions/` | Action registry |
| `docker-compose.yml` | Stack orchestration |
| `README.md` | Architecture overview |

## Core Concepts

### Separation of Concerns
- **Configurator**: Manages rules/config (never executes rules)
- **Microservices**: Execute rules (never manage other services' rules)
- **Redis**: Stores state and broadcasts changes
- **Shared Code**: Utilities live outside all services

### Rule Scopes
- **Global** (`service: "*"`): Execute on ALL services
- **Service-Scoped** (`service: "my-service"`): Execute on one service

### Real-Time Propagation
- Rules stored in Redis with `rule:{service}:{name}` keys
- Changes published to `rules:{service}:changes` Pub/Sub channel
- Microservices subscribe and patch cache instantly (~1ms)
- Zero HTTP polling, zero restarts

### Lifecycle Events
- `system_boot`: Fires when service starts (all rules matching this event)
- `system_shutdown`: Fires when service stops
- Custom events: Service-defined events for business logic

## Example Scenarios

### Scenario 1: Add a Payment Service Rule
```
User: "Add a rule that freezes accounts with transactions > $50k"

Claude Code will:
1. Create rule with service="payment-service"
2. Set trigger.event to "payment_processed"
3. Condition: "amount > 50000"
4. Action: "freeze-account"
5. POST to configurator
6. Verify via logs: payment-service receives and executes it
```

### Scenario 2: Add Cross-Service Monitoring
```
User: "Create a global rule that alerts if any service is unhealthy"

Claude Code will:
1. Create rule with service="*" (global)
2. Set trigger.event to "health_check_failed"
3. Condition: "status == 'unhealthy'"
4. Action: "send-alerts" with channels=["slack"]
5. Verify: All services subscribe to rules:*:changes
6. Confirm execution on all services
```

### Scenario 3: Scaffold Notification Service
```
User: "Create a notification-service microservice"

Claude Code will:
1. Run: ./scaffold-microservice.sh notification-service 8005
2. Review generated main.py
3. Add custom actions for email, SMS, etc.
4. Generate docker-compose entry
5. Build and test the service
6. Create boot rules for it
```

## Verification Commands

```bash
# Check Configurator API
curl http://localhost:8002/swagger

# List all rules
curl http://localhost:8002/rules/\*
curl http://localhost:8002/rules/payment-service

# Check Redis rules storage
docker exec redis redis-cli -p 6379 KEYS "rule:*"

# Check Pub/Sub channels
docker exec redis redis-cli -p 6379 PUBSUB CHANNELS

# Check service logs
docker logs aletrs-telegram-slack-payment-service-1 -f

# Trigger an event
curl -X POST http://localhost:8003/run-rules \
  -H "Content-Type: application/json" \
  -d '{"event": "my_event", "context": {"amount": 50000}}'
```

## Architecture Diagram

```
REQUEST (CRUD Rule)
    ↓
CONFIGURATOR (Port :8002)
    ├→ Store in Redis
    └→ Publish to Pub/Sub
        ↓
        REDIS (Port 6379)
        ├→ Store rule:{service}:{name}
        └→ Broadcast on rules:{service}:changes
            ↓
            MICROSERVICES (Port :8003+)
            ├→ Subscribe to rules:{service}:changes
            ├→ Subscribe to rules:*:changes (global)
            ├→ Receive via Pub/Sub
            ├→ Patch in-memory cache
            └→ Execute on next event
```

## When to Use This Skill

✅ **Use When:**
- Building event-driven microservices
- Need dynamic rules without restarts
- Managing cross-cutting concerns (monitoring, security)
- Want separation of rule management from execution
- Need real-time rule propagation

❌ **Don't Use When:**
- Simple CRUD application (use standard REST + DB)
- Tightly coupled services (use monolith)
- Latency-sensitive gaming (use WebSockets + in-memory)
- Batch processing (use message queues)

## Troubleshooting Paths

### "Rule not executing"
1. Check condition syntax (valid Python?)
2. Verify event name
3. Check logs
4. Manually trigger `/run-rules`

### "Global rule not on all services"
1. Verify `service: "*"` in rule
2. Check `rules:*:changes` subscription
3. Check Redis Pub/Sub

### "Config not loading"
1. Verify `.env` exists
2. Call `POST /config`
3. Check Redis `config/*` keys

## Links & Resources

- **Main Documentation**: `MICROSERVICE_SKILL.md`
- **Architecture Overview**: `README.md`
- **Scaffold Script**: `./scaffold-microservice.sh`
- **API Reference**: `http://localhost:8002/swagger`

## Support

For issues or questions about this skill:
1. Check `MICROSERVICE_SKILL.md` for detailed docs
2. Review example microservices in `payment-service/`
3. Check Docker logs for errors
4. Verify Redis state
5. Test with `/run-rules` endpoint

---

**Version:** 1.0
**Last Updated:** 2026-03-03
**Skill Type:** Architecture + Scaffolding + Verification

---

## Author

**Mahesh Vaidya** — Sovereign Engineer
Bengaluru, India

- **LinkedIn:** https://www.linkedin.com/in/gitbangalore/
- **Email:** mahesh.vaidya@awanipro.com | forvaidya@gmail.com
