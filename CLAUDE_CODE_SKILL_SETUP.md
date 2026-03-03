# Claude Code Skill: Microservice Rule Engine

## Overview

This project now includes a **complete Claude Code skill** that enables Claude Code to:
1. ✅ **Understand** the microservice architecture pattern
2. ✅ **Scaffold** new microservices from templates
3. ✅ **Manage** rules (create, update, delete)
4. ✅ **Verify** deployments and rule execution
5. ✅ **Troubleshoot** issues

When you place this folder in a Claude Code context, Claude will recognize the skill and automatically assist with microservice-related tasks.

---

## What's Included

### 1. **SKILL.md** — Skill Definition
The entry point that Claude Code reads to understand:
- What the skill does
- When to activate it (pattern recognition)
- Quick start commands
- Example scenarios
- Troubleshooting paths

**Claude Code will activate this skill when you ask:**
```
"Create a new microservice"
"Explain the architecture"
"Create a global rule"
"Why isn't this rule executing?"
```

### 2. **MICROSERVICE_SKILL.md** — Complete Documentation
Comprehensive guide covering:
- Architecture overview (Configurator, Microservices, Redis, Shared code)
- Rule schema (global vs service-scoped)
- API reference
- File structure
- Microservice lifecycle
- Best practices

**Claude Code will reference this when:**
- Explaining the architecture
- Creating new rules
- Setting up new services
- Troubleshooting issues

### 3. **scaffold-microservice.sh** — Scaffolding Script
Automated tool to generate new microservices:

```bash
./scaffold-microservice.sh my-service 8004
```

Creates:
- `my-service/main.py` — FastAPI app with rule engine (ready to customize)
- `my-service/requirements.txt` — Dependencies
- `my-service/Dockerfile` — Container image
- `my-service/docker-compose-entry.yml` — Docker Compose snippet

**Claude Code can:**
- Run this script to create new services
- Explain what each generated file does
- Help customize actions and rules
- Integrate into docker-compose.yml

### 4. **README.md** — Architecture Overview
Updated to emphasize:
- Separation of Concerns pattern
- Global rules (service: "*") vs service-scoped rules
- Real-time Pub/Sub propagation
- Configuration in Redis
- Shared code outside microservices

---

## How Claude Code Uses This Skill

### Scenario 1: User Asks for New Microservice
```
User: "Create an order-service microservice"

Claude Code will:
1. Activate SKILL.md (recognizes the request)
2. Read MICROSERVICE_SKILL.md for patterns
3. Run: ./scaffold-microservice.sh order-service 8005
4. Review generated files
5. Suggest customizations
6. Help add docker-compose entry
7. Help create initial rules
```

### Scenario 2: User Asks to Create Rules
```
User: "Add a global rule that alerts if any service is unhealthy"

Claude Code will:
1. Reference MICROSERVICE_SKILL.md (rule schema)
2. Understand service="*" means global rule
3. Generate curl command to create rule
4. Explain which services will receive it
5. Show verification steps
```

### Scenario 3: User Asks to Explain Architecture
```
User: "Why does this system use Redis Pub/Sub?"

Claude Code will:
1. Reference README.md (architecture section)
2. Reference MICROSERVICE_SKILL.md (real-time awareness)
3. Explain the trade-offs
4. Show comparison table
5. Verify with Redis PUBSUB CHANNELS
```

### Scenario 4: Troubleshooting
```
User: "The global rule isn't executing on payment-service"

Claude Code will:
1. Check SKILL.md (troubleshooting section)
2. Verify redis-cli PUBSUB CHANNELS
3. Check docker logs
4. Verify service: "*" in rule
5. Test with POST /run-rules
```

---

## File Structure

```
aletrs-telegram-slack/
├── SKILL.md                        ← Claude Code skill definition
├── MICROSERVICE_SKILL.md           ← Complete pattern documentation
├── CLAUDE_CODE_SKILL_SETUP.md      ← This file
├── scaffold-microservice.sh        ← Scaffolding tool
│
├── configurator/
│   ├── main.py                     (Rule/Config CRUD API)
│   ├── Dockerfile
│   └── requirements.txt
│
├── payment-service/                (Example microservice)
│   ├── main.py
│   ├── Dockerfile
│   └── requirements.txt
│
├── shared/
│   ├── alerts/                     (Notification library)
│   │   ├── telegram.py
│   │   ├── slack.py
│   │   └── client.py
│   ├── actions/                    (Action registry)
│   │   └── registry.py
│   └── config/                     (Config loader)
│       └── loader.py
│
├── docker-compose.yml
├── default-rule.json
├── .env
└── README.md                       (Architecture overview)
```

---

## Quick Start: For Claude Code Users

### 1. Recognize the Skill
Claude Code automatically recognizes this skill from:
- `SKILL.md` (metadata)
- File structure (standard microservice layout)
- Keywords in documents

### 2. Ask Questions
```
"Create a notification-service microservice"
"Add a rule that monitors payment processing"
"Verify all global rules are executing"
"Show me the Pub/Sub channels"
```

### 3. Claude Code Will
- Reference the skill documentation
- Run scaffolding commands
- Verify deployments
- Create rules
- Troubleshoot issues

### 4. Example Interaction

**You:** "Create a notification-service on port 8005"

**Claude Code:**
```bash
# I'll scaffold the notification-service for you
./scaffold-microservice.sh notification-service 8005
```
Creates `/notification-service` with:
- FastAPI app ready for rule engine
- Standard actions (log, send-alerts)
- Dockerfile and requirements
- Docker-compose entry

Then I'll:
1. Show the generated `main.py`
2. Suggest actions to register (email, SMS, webhook)
3. Help create the docker-compose entry
4. Build and test the service
5. Create initial rules for it

---

## Verifying the Skill Setup

### Check Files Exist
```bash
ls -la SKILL.md MICROSERVICE_SKILL.md scaffold-microservice.sh
```

### Test Scaffolding
```bash
./scaffold-microservice.sh test-service 8004
# Verify files created
ls -la test-service/
# Clean up
rm -rf test-service/
```

### Verify Current System
```bash
# Check configurator
curl http://localhost:8002/swagger

# List rules
redis-cli -p 6379 KEYS "rule:*"

# Check Pub/Sub channels
redis-cli -p 6379 PUBSUB CHANNELS

# Verify microservice
docker logs aletrs-telegram-slack-payment-service-1
```

---

## Pattern Recognition: When Claude Activates

Claude Code will activate this skill when it detects:

### Keywords
- "microservice"
- "rule engine"
- "scaffold"
- "global rule"
- "service-scoped"
- "Pub/Sub"
- "configurator"

### Files Present
- `SKILL.md` — Skill metadata
- `MICROSERVICE_SKILL.md` — Full documentation
- `scaffold-microservice.sh` — Tool presence
- `configurator/` — Configurator service
- `shared/` — Shared libraries
- `docker-compose.yml` — Stack composition

### Questions
- "How do I create a new microservice?"
- "What's the separation of concerns here?"
- "Why use Redis Pub/Sub?"
- "How do global rules work?"
- "Create a rule that..."
- "Debug why this rule isn't executing"

---

## For Future Use: Extending the Skill

### Add More Documentation
1. Create `PATTERNS.md` for advanced patterns
2. Create `TROUBLESHOOTING.md` for edge cases
3. Update `SKILL.md` with new keywords

### Add More Templates
1. Create templates for specific service types:
   - `template-api-service/` — REST API service
   - `template-worker-service/` — Background job service
   - `template-event-service/` — Event publisher service
2. Update scaffold script to support `--template` flag

### Add Verification Tools
1. Create `verify-system.sh` to check health
2. Create `test-rules.sh` to verify rule execution
3. Create `docker-logs-all.sh` to check all services

---

## Key Concepts: Quick Reference

### Separation of Concerns
| Component | Responsibility | Never Does |
|---|---|---|
| **Configurator** | CRUD Rules/Config | Execute rules |
| **Microservice** | Execute rules | Manage other services |
| **Redis** | Store state, broadcast | Run business logic |
| **Shared Code** | Utilities (alerts, actions) | Service-specific logic |

### Rule Scopes
| Scope | Service Field | Execution | Use Case |
|---|---|---|---|
| **Global** | `"*"` | ALL services | Cross-cutting concerns |
| **Service-Scoped** | `"my-service"` | ONE service | Domain-specific logic |

### Real-Time Propagation
```
Rule Change → Configurator → Redis Pub/Sub → All Subscribers → In-Memory Cache Update
                                     ↓
                              Instant (~1ms)
                              No HTTP calls
                              No restarts
                              No polling
```

---

## Commands Reference

### Scaffold a Service
```bash
./scaffold-microservice.sh my-service 8004
```

### Create Service-Scoped Rule
```bash
curl -X POST http://localhost:8002/rules/my-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "my_rule",
    "trigger": {"event": "my_event"},
    "condition": "amount > 100",
    "action": "log",
    "params": {"message": "Rule triggered"}
  }'
```

### Create Global Rule
```bash
curl -X POST http://localhost:8002/rules/\* \
  -H "Content-Type: application/json" \
  -d '{
    "name": "global_rule",
    "service": "*",
    "trigger": {"event": "system_boot"},
    "condition": "event == \"system_boot\"",
    "action": "log",
    "params": {"message": "Global rule executed"}
  }'
```

### Check Pub/Sub Channels
```bash
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 PUBSUB CHANNELS
```

### View Redis Rules
```bash
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 KEYS "rule:*"
```

### Trigger Rule Execution
```bash
curl -X POST http://localhost:8003/run-rules \
  -H "Content-Type: application/json" \
  -d '{"event": "system_boot"}'
```

---

## Summary

This folder now contains a **complete Claude Code skill** that enables:

✅ **Architecture Understanding** — Claude explains the pattern
✅ **Service Scaffolding** — Claude generates new services
✅ **Rule Management** — Claude creates and verifies rules
✅ **Deployment Verification** — Claude checks system health
✅ **Troubleshooting** — Claude debugs issues

When you move this folder to a Claude Code workspace, Claude Code will:
1. **Detect** the skill files (SKILL.md, MICROSERVICE_SKILL.md)
2. **Activate** when relevant keywords are mentioned
3. **Assist** with microservice-related tasks
4. **Reference** the documentation automatically
5. **Execute** scaffolding scripts
6. **Verify** deployments and rules

---

## Next Steps

1. **Share this folder** with Claude Code users
2. **Reference SKILL.md** when asking for microservice help
3. **Use scaffold-microservice.sh** to create new services
4. **Refer to MICROSERVICE_SKILL.md** for detailed patterns
5. **Trust Claude Code** to help with architecture decisions

---

**Version:** 1.0
**Created:** 2026-03-03
**Verified:** ✅ Global rules working end-to-end
**Ready for Use:** ✅ Yes
