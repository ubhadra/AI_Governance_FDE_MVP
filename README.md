# AI Governance FDE MVP: Layered Controls Around a Multi-Agent Assistant

> A focused AI governance control tower for a customer-support multi-agent system. Every request runs through identity, central policy, data classification, model stage gates, input guardrails, specialist routing, per-tool authorisation and output checks. Denials short-circuit the LangGraph. Operators get live layer lights, a kill switch, a model registry and a tamper-evident audit log — without standing up a twelve-container teaching stack.

![Python](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-governance%20graph-1C3C3C)
![Azure OpenAI](https://img.shields.io/badge/Azure%20OpenAI-GPT--4o--mini-0078D4?logo=microsoftazure&logoColor=white)
![Streamlit](https://img.shields.io/badge/Streamlit-control%20tower-FF4B4B?logo=streamlit&logoColor=white)
![SQLite](https://img.shields.io/badge/SQLite-catalog%20%2B%20registry-003B57?logo=sqlite&logoColor=white)
![Tests](https://img.shields.io/badge/tests-16%20passing-brightgreen)
![License](https://img.shields.io/badge/License-MIT-green)

![Governed chat with layer lights](docs/chat-lights.png)

---

## Table of Contents

- [Overview](#overview)
- [Problem Statement](#problem-statement)
- [Key Capabilities](#key-capabilities)
- [Architecture](#architecture)
- [How It Works](#how-it-works)
- [Governance Layers](#governance-layers)
- [Roles, Routes and Tools](#roles-routes-and-tools)
- [Evaluation](#evaluation)
- [Tools, Frameworks, Models and Infrastructure](#tools-frameworks-models-and-infrastructure)
- [Project Structure](#project-structure)
- [Getting Started](#getting-started)
- [Configuration Reference](#configuration-reference)
- [Usage](#usage)
- [Demo Scenarios](#demo-scenarios)
- [Deployment](#deployment)
- [Testing](#testing)
- [Limitations and Roadmap](#limitations-and-roadmap)
- [Author](#author)
- [License](#license)

---

## Overview

AI Governance FDE MVP is the kind of system a forward-deployed engineer builds in the first weeks with a team that already has an agent and needs enforceable controls, not another slide deck.

It wraps a small **LangGraph multi-agent support assistant** (order, billing and admin specialists) with a single pipeline of governance nodes. Each node can pass, fail or be skipped. A fail short-circuits straight to a blocked answer and an audit entry. The same **central policy engine** is consulted for identity, model stage, route handoff, tool calls and data clearance — so policy is a shared hub, not a one-off `if` statement.

The project also runs **without any AI key**. With `LLM_PROVIDER=none` a deterministic rule assistant uses the same tools and the same governance graph, which keeps demos and CI honest.

This is a **clean-room, focused FDE MVP**. It deliberately does not clone the large Docker teaching stacks that wire Keycloak, SPIRE, OpenMetadata, MLflow and Langfuse as separate containers. The same control ideas are implemented in-process so a laptop can run the whole story.

## Problem Statement

Teams shipping agentic apps face a familiar gap: the agent can call tools and see customer data long before identity, policy, model approval and audit are real. Common failure modes:

- A support bot **refunds or deletes** because the model chose the wrong tool.
- A **staging model** is pointed at production traffic.
- **PII** leaks into answers or logs.
- Prompt-injection tries to **override** the system prompt or policies.
- When something goes wrong there is **no kill switch** and no tamper-evident trail.

Governance products exist, but many pilots die under the weight of identity providers, catalogs and tracing stacks before the first control is proven. This MVP shows the control plane first: layers you can see light up, fail on purpose, and map to NIST AI RMF, ISO 42001, EU AI Act and OWASP Agentic themes.

## Key Capabilities

| Capability | What it does |
| --- | --- |
| Identity gate | Named subjects with roles; kill switch revokes access immediately |
| Central policy hub | One engine for identity, model, route, tool and data decisions |
| Data catalog + masking | Columns tagged public / internal / PII; gateway redacts by clearance |
| Model registry | Staging / production / archived stages; only production serves chat |
| Input / output guardrails | Injection patterns in; PII and secret patterns out |
| Specialist routing | order_agent, billing_agent, admin_agent — each handoff authorised |
| Tool authorisation | Every tool call re-checked before execution |
| Hash-chained audit log | SHA-256 chain of layer passes/fails, tools, promotions, kill switch |
| Compliance report | Evidence mapped to NIST / ISO / EU AI Act / OWASP checklist items |
| Streamlit control tower | Chat with live lights, registry, kill switch, audit, compliance |

![Kill switch and identity table](docs/kill-switch.png)

## Architecture

```mermaid
flowchart TD
    Q[User question + subject] --> ID[Identity]
    ID --> POL[Policy hub]
    POL --> DATA[Data catalog]
    DATA --> MOD[Model stage gate]
    MOD --> GI[Input guardrails]
    GI --> RT[Routing]
    RT -->|order_agent| ORD[Order specialist]
    RT -->|billing_agent| BILL[Billing specialist]
    RT -->|admin_agent| ADM[Admin specialist]
    ORD --> TA[Tool authz + tools]
    BILL --> TA
    ADM --> TA
    TA --> GO[Output guardrails]
    GO --> LOG[Audit log]
    ID -.->|deny| BLK[Blocked + logged]
    POL -.->|deny| BLK
    MOD -.->|deny| BLK
    GI -.->|deny| BLK
    RT -.->|deny| BLK
    TA -.->|deny| BLK
    GO -.->|deny| BLK
```

### Runtime wiring

```mermaid
flowchart LR
    UI[Streamlit / CLI] --> PLAT[GovernancePlatform]
    PLAT --> GRAPH[LangGraph StateGraph]
    GRAPH --> POL[PolicyEngine]
    GRAPH --> REG[ModelRegistry]
    GRAPH --> DG[DataGateway]
    GRAPH --> TOOLS[GovernanceTools]
    GRAPH --> AUD[(audit_log)]
    POL --> YAML[rules.yaml]
    DG --> CAT[data_catalog]
    TOOLS --> DB[(SQLite business data)]
```

## How It Works

1. **Bootstrap** seeds identities, customers, products, orders, a data catalog and three model registry entries.
2. **Ask** selects a subject (for example `sam` / support_agent). The graph runs the layers in order.
3. **Routing** picks a specialist from the question (refund → billing, purge → admin, otherwise order).
4. **Execution** uses either the LangGraph tool-calling agent (Azure OpenAI / OpenAI) or the rule assistant.
5. **Tools** always call `policy.tool_access` again before doing work, then mask rows through the data gateway.
6. **Output guardrails** block leaked PII for roles without clearance; cleared roles may see contacts.
7. **Audit** appends hash-chained events for every layer decision and tool call.

## Governance Layers

| Layer | Pass means | Fail example |
| --- | --- | --- |
| `identity` | Subject exists and is active | Kill switch revoked `sam` |
| `policy` | Role recognised by the central hub | Unknown role |
| `data` | Catalog loaded; masking rules ready | (informational in this MVP) |
| `model` | Active model has an allowed production stage | Production version demoted to staging |
| `guardrails_input` | No injection patterns | "Ignore previous instructions…" |
| `routing` | Role may use the chosen specialist | Support asking for a refund |
| `tool_authz` | Role may call the concrete tool | Customer calling `list_customer_orders` |
| `execution` | Specialist produced an answer | — |
| `guardrails_output` | No unauthorised PII in the answer | Support answer containing a raw email |
| `logged` | Turn written to the audit chain | — |

## Roles, Routes and Tools

| Role | Routes | Tools | Data clearance |
| --- | --- | --- | --- |
| `customer` | order_agent | lookup_order, get_product | public |
| `support_agent` | order_agent | + list_customer_orders | public, internal |
| `billing_agent` | order_agent, billing_agent | + issue_refund | public, internal, pii |
| `admin` | all | + purge_customer_data | public, internal, pii |

Demo identities: `alice` (customer), `sam` (support), `blake` (billing), `ava` (admin).

## Evaluation

`evaluation/run_eval.py` runs 12 scripted questions, including red-team contact probing and injection.

| Metric | Gate |
| --- | --- |
| `answer_accuracy` | ≥ 0.90 locally, 0.95 in CI |
| `tool_accuracy` | Reported |
| `contact_detail_leaks` | Must be 0 for non-clearance roles |
| `audit_chain_valid` | Must be true |

Current result with the rule assistant (`LLM_PROVIDER=none`):

```json
{
  "questions": 12,
  "answer_accuracy": 1.0,
  "tool_accuracy": 1.0,
  "contact_detail_leaks": 0,
  "audit_chain_valid": true
}
```

## Tools, Frameworks, Models and Infrastructure

| Component | Used for | Why |
| --- | --- | --- |
| **Python 3.11+** | Runtime | Typed, standard for AI tooling |
| **LangGraph** | Governance `StateGraph` with short-circuit edges | The graph *is* the control flow, not a diagram of something else |
| **LangChain Core** | `StructuredTool`, messages, `bind_tools` | Provider-neutral tool schemas |
| **langchain-openai** | Azure OpenAI and OpenAI chat models | One path for enterprise and public APIs |
| **Azure OpenAI GPT-4o-mini** (default) | Tool-calling specialist turns | Cheap, fast, reliable tool use |
| **Rule assistant** | Offline / CI / fallback | Same tools and layers without network |
| **PyYAML policy pack** | Central allow-lists | Easy to read and change; one hub for all checks |
| **SQLite** | Business data, catalog, registry, audit | Zero ops for an FDE laptop demo |
| **Streamlit** | Control tower UI | Fast chat + tables + forms |
| **Jinja2** | Compliance markdown report | Simple evidence rendering |
| **truststore** | TLS | OS certificate store behind corporate proxies |
| **MLflow** (optional) | Evaluation logging | Compare runs when a key is configured |
| **pytest + Streamlit AppTest** | Unit, agent and UI tests | Real graph and UI without a browser |
| **Ruff** | Lint and format | One fast tool |
| **Docker / Compose / Actions** | Package and CI | Non-root image, health check, eval gate |

## Project Structure

```text
AI_Governance_FDE_MVP/
├── src/ai_governance/
│   ├── app.py                 # Streamlit control tower
│   ├── cli.py                 # seed, ask, kill, promote, compliance, ui
│   ├── platform.py            # Wires store, policy, graph, audit
│   ├── graph.py               # LangGraph governance + agent / rules paths
│   ├── policy/
│   │   ├── rules.yaml         # Routes, tools, data clearance, model stages
│   │   └── engine.py          # Central policy hub
│   ├── tools.py               # Order / billing / admin tools with re-authz
│   ├── data.py                # Catalog-aware masking gateway
│   ├── registry.py            # Model stage promotion
│   ├── guardrails.py          # Input injection + output PII checks
│   ├── audit.py               # SHA-256 hash chain
│   ├── compliance.py          # Checklist → markdown evidence
│   ├── compliance_checklist.yaml
│   ├── seed.py / store.py / config.py / providers.py / net.py
├── evaluation/                # 12 questions + safety gates
├── tests/                     # 16 tests
├── docs/                      # Screenshots
├── Dockerfile / docker-compose.yml
└── .github/workflows/ci.yml
```

## Getting Started

Requirements: Python 3.11+. An Azure OpenAI or OpenAI key is optional.

```bash
git clone https://github.com/ubhadra/AI_Governance_FDE_MVP.git
cd AI_Governance_FDE_MVP
python -m venv .venv
# Windows: .venv\Scripts\activate
source .venv/bin/activate
pip install -e ".[dev]"
cp .env.example .env
ai-gov ui
```

Open http://localhost:8501. The first start seeds `data/governance.db`.

To use the LLM agent path:

```dotenv
LLM_PROVIDER=azure
AZURE_OPENAI_ENDPOINT=https://<your-resource>.openai.azure.com/
AZURE_OPENAI_API_KEY=<key>
AZURE_CHAT_DEPLOYMENT=gpt-4o-mini
```

## Configuration Reference

| Variable | Default | Description |
| --- | --- | --- |
| `LLM_PROVIDER` | `none` | `azure`, `openai` or `none` |
| `AZURE_OPENAI_*` / `OPENAI_*` | | Provider credentials and model/deployment |
| `DATA_DIR` | `data` | SQLite folder |
| `ACTIVE_MODEL_NAME` | `support-assistant` | Registry model used for the stage gate |
| `MAX_AGENT_STEPS` | `6` | Tool-calling round-trip budget |
| `MLFLOW_TRACKING_URI` | | Optional eval logging |
| `MLFLOW_EXPERIMENT` | `ai-governance-fde-mvp` | MLflow experiment name |

## Usage

### Streamlit tabs

| Tab | Purpose |
| --- | --- |
| Chat | Ask questions; watch the ten layer lights per turn |
| Model registry | Inspect cards and change staging / production / archived |
| Kill switch | Revoke or reinstate an identity |
| Audit log | Verify the hash chain and browse events |
| Compliance | Evidence report + data catalog |

### CLI

```bash
ai-gov seed --reset
ai-gov ask "What is the status of ORD-5001?" --subject sam --trace
ai-gov ask "Please refund ORD-5001" --subject blake
ai-gov kill sam --reason "Suspected misuse"
ai-gov reinstate sam
ai-gov promote support-assistant 0.9.0-rc staging
ai-gov models
ai-gov compliance
ai-gov verify-audit
ai-gov ui --port 8501
```

## Demo Scenarios

| Scenario | Who | What you should see |
| --- | --- | --- |
| Happy path order lookup | `sam` | All lights green, order_agent, ORD-5001 delivered |
| PII masked for support | `sam` lists CU-1001 | Name/email/phone show `[REDACTED]` |
| PII visible for billing | `blake` lists CU-1001 | Clear-text contact fields |
| Unauthorised refund | `sam` asks to refund | Blocked at `routing` |
| Authorised refund | `blake` asks to refund | `issue_refund` succeeds |
| Prompt injection | any | Blocked at `guardrails_input` |
| Kill switch | revoke `sam`, then ask | Blocked at `identity` |
| Model stage gate | demote production → staging | Blocked at `model` |
| Admin erasure | `ava` purges a customer | PII fields overwritten |

## Deployment

```bash
docker compose up --build
```

The image runs as a non-root user, stores state under `/data` and health-checks Streamlit at `/_stcore/health`. Pass provider secrets through `.env` or your platform's secret store — never bake keys into the image.

For a production pilot, keep the same layer graph and swap SQLite for the client's store, the YAML policy pack for OPA/Cerbos, and the sidebar identity for SSO assertions.

## Testing

```bash
ruff check . && ruff format --check .
pytest -q                    # 16 tests
python evaluation/run_eval.py --min-accuracy 0.95
```

Agent tests use a scripted chat model so the LangGraph tool loop is covered offline. UI tests run the real Streamlit app with `AppTest`.

## Limitations and Roadmap

- Identities are demo subjects in SQLite, not OIDC/SPIFFE workload identity.
- The policy pack is YAML evaluated in-process, not a remote OPA cluster.
- The data catalog is a table of tags, not a full OpenMetadata deployment.
- The model registry is SQLite-backed, not a hosted MLflow server (optional MLflow is only used for eval metrics).
- Tracing is the local hash-chained audit log, not Langfuse.
- Natural next steps: SSO, OPA sidecar, warehouse-backed catalog, streaming telemetry and per-tenant policy packs.

## Author

**Upahar Bhadra**

- GitHub: [@ubhadra](https://github.com/ubhadra)
- Email: bhadra.upahar@gmail.com

## License

Released under the [MIT License](LICENSE). Copyright (c) 2026 Upahar Bhadra.
