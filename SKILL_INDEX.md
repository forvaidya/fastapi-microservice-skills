# Claude Code Skill Index

## 📚 Microservice Rule Engine Skill

A Claude Code skill for building **event-driven microservices** with centralized rule management.

---

## 📖 Documentation Files

### 1. **SKILL.md** — START HERE
   - Skill metadata and overview
   - Pattern recognition (when Claude activates)
   - Quick start examples
   - Troubleshooting paths
   - **Use this to:** Understand what the skill does

### 2. **MICROSERVICE_SKILL.md** — COMPREHENSIVE GUIDE
   - Complete architecture explanation
   - Rule schema details (global vs service-scoped)
   - API reference
   - Microservice lifecycle
   - Redis structure
   - Shared libraries guide
   - **Use this to:** Learn the full pattern

### 3. **README.md** — ARCHITECTURE OVERVIEW
   - System architecture diagram
   - Component descriptions
   - Real-time awareness mechanism
   - Configuration management
   - **Use this to:** Quick visual understanding

### 4. **CLAUDE_CODE_SKILL_SETUP.md** — THIS SKILL'S SETUP
   - How Claude Code uses this skill
   - Scenario examples
   - File structure
   - Pattern recognition details
   - Extension ideas
   - **Use this to:** Understand Claude Code integration

### 5. **RULE_DELETION_FLOW.md** — DELETION BEHAVIOR
   - Complete deletion flow (step-by-step)
   - Redis updates on deletion
   - Pub/Sub broadcast to microservices
   - Cache cleanup
   - Latency & performance
   - Edge cases & error handling
   - **Use this to:** Understand what happens when rules are deleted

### 6. **VERIFICATION_REPORT.md** — TEST RESULTS
   - System verification checklist
   - Test results for all features
   - Global vs service-scoped rules verified
   - Real-time propagation confirmed
   - **Use this to:** See proof that the system works

---

## 🛠️ Tools & Scripts

### **scaffold-microservice.sh** — Scaffolding Tool
```bash
./scaffold-microservice.sh my-service 8004
```
Generates new microservice with:
- FastAPI app template
- Rule engine integration
- Dockerfile
- Docker-compose entry
- Requirements file

---

## 🏗️ Project Structure

```
├── 📄 SKILL.md                     ← Skill definition
├── 📄 MICROSERVICE_SKILL.md        ← Complete docs
├── 📄 CLAUDE_CODE_SKILL_SETUP.md   ← This integration
├── 📄 SKILL_INDEX.md               ← You are here
├── 📄 README.md                    ← Architecture overview
│
├── 🔧 scaffold-microservice.sh     ← Scaffolding tool
│
├── 📦 configurator/                ← Rule/Config CRUD API
├── 📦 payment-service/             ← Example microservice
├── 📦 shared/
│   ├── alerts/                     ← Notification library
│   ├── actions/                    ← Action registry
│   └── config/                     ← Config loader
│
├── 🐳 docker-compose.yml           ← Stack definition
├── .env                            ← Secrets
└── default-rule.json               ← Seed data
```

---

## 🎯 Quick Commands

### Scaffold a Service
```bash
./scaffold-microservice.sh my-service 8004
```

### Create a Service Rule
```bash
curl -X POST http://localhost:8002/rules/my-service \
  -H "Content-Type: application/json" \
  -d '{
    "name": "rule_name",
    "trigger": {"event": "event_name"},
    "condition": "condition_expression",
    "action": "action_name",
    "params": {"key": "value"}
  }'
```

### Create a Global Rule (all services)
```bash
curl -X POST http://localhost:8002/rules/\* \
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

### Check Pub/Sub Channels
```bash
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 PUBSUB CHANNELS
```

### View Rules in Redis
```bash
docker exec aletrs-telegram-slack-redis-1 redis-cli -p 6379 KEYS "rule:*"
```

---

## 🔄 Skill Activation

Claude Code automatically activates this skill when you mention:

### Keywords
- "microservice"
- "rule engine"
- "scaffold"
- "global rule"
- "service-scoped"
- "Pub/Sub"
- "configurator"

### Questions
- "Create a new microservice"
- "How does the architecture work?"
- "Add a global rule"
- "Why isn't this rule executing?"
- "What's the separation of concerns?"

---

## 📋 Pattern Summary

### Separation of Concerns
```
Configurator  → Manages rules/config (CRUD)
Microservices → Execute rules (events)
Redis         → Stores state + broadcasts (Pub/Sub)
Shared Code   → Utilities (outside services)
```

### Rule Scopes
```
Global (service: "*")        → ALL services execute
Service-Scoped (service: "X") → Only X service executes
```

### Real-Time Flow
```
Rule Change → Configurator → Redis Pub/Sub → Cache Update → Instant Execution
             (publish)      (broadcast)      (~1ms)
```

---

## ✅ Verification Checklist

- [ ] Files created:
  - [ ] SKILL.md
  - [ ] MICROSERVICE_SKILL.md
  - [ ] CLAUDE_CODE_SKILL_SETUP.md
  - [ ] scaffold-microservice.sh

- [ ] System tested:
  - [ ] Configurator running
  - [ ] Redis storing rules
  - [ ] Microservices subscribing
  - [ ] Service-scoped rules working
  - [ ] Global rules working
  - [ ] Pub/Sub propagation verified

- [ ] Scaffold script:
  - [ ] Executable (`chmod +x scaffold-microservice.sh`)
  - [ ] Generates valid microservices
  - [ ] Creates proper docker-compose entries

---

## 🚀 Getting Started

### For New Users
1. Read **SKILL.md** (3 min)
2. Read **README.md** (5 min)
3. Try: `./scaffold-microservice.sh test-service 8004`
4. Read **MICROSERVICE_SKILL.md** (15 min)

### For Claude Code Integration
1. Ensure all files present
2. Claude will auto-detect skill
3. Ask Claude to help with microservices
4. Claude references documentation automatically

### For Project Users
1. Use `scaffold-microservice.sh` for new services
2. Reference **MICROSERVICE_SKILL.md** for rules
3. Check **SKILL.md** troubleshooting section
4. Verify with provided commands

---

## 🔗 File Navigation

| Want to... | Read... |
|---|---|
| Understand what the skill does | SKILL.md |
| Learn the architecture | README.md |
| Get all details | MICROSERVICE_SKILL.md |
| See how Claude uses it | CLAUDE_CODE_SKILL_SETUP.md |
| Understand rule deletion | RULE_DELETION_FLOW.md |
| Verify the system works | VERIFICATION_REPORT.md |
| Scaffold a service | scaffold-microservice.sh |
| Find something | SKILL_INDEX.md (you are here) |

---

## 🆘 Need Help?

### "I want to create a microservice"
→ Run `./scaffold-microservice.sh my-service 8004`
→ Read **MICROSERVICE_SKILL.md** section: "Creating a New Microservice"

### "I want to understand the pattern"
→ Read **README.md** (visual overview)
→ Read **MICROSERVICE_SKILL.md** (detailed explanation)

### "I want to create a rule"
→ Read **SKILL.md** section: "Quick Start"
→ Reference examples in **MICROSERVICE_SKILL.md** section: "Rule Schema"

### "Something isn't working"
→ Check **SKILL.md** section: "Troubleshooting Paths"
→ Run verification commands

### "I want to use this with Claude Code"
→ Read **CLAUDE_CODE_SKILL_SETUP.md**
→ Ask Claude: "Help me with microservices"

---

## 📊 Complexity Levels

| Level | Read | Do |
|---|---|---|
| **Beginner** | SKILL.md + README.md | Scaffold a service |
| **Intermediate** | MICROSERVICE_SKILL.md | Create rules |
| **Advanced** | All docs + source code | Extend the skill |

---

## ✨ Key Features

✅ **Separation of Concerns** — Clear role boundaries
✅ **Real-Time Updates** — Redis Pub/Sub (~1ms latency)
✅ **Global Rules** — Execute on all microservices
✅ **Service-Scoped Rules** — Execute on one service
✅ **Zero Restarts** — Rules change live
✅ **Scaffolding** — Generate new services instantly
✅ **Claude Integration** — Ask Claude for help
✅ **Well Documented** — Complete guides included

---

## 📝 Version Info

- **Skill Version:** 1.0
- **Created:** 2026-03-03
- **Status:** ✅ Production Ready
- **Verified:** Global rules end-to-end tested
- **Documentation:** Complete

---

## 🎓 Learn More

1. **Architecture Pattern:** Read README.md → MICROSERVICE_SKILL.md
2. **Rule Engine:** MICROSERVICE_SKILL.md → "Rule Schema" section
3. **Creating Services:** scaffold-microservice.sh → MICROSERVICE_SKILL.md → "Creating a New Microservice"
4. **Troubleshooting:** SKILL.md → "Troubleshooting Paths"
5. **Claude Integration:** CLAUDE_CODE_SKILL_SETUP.md

---

**Ready to use!** Start with SKILL.md or ask Claude Code for help with microservices. 🚀
