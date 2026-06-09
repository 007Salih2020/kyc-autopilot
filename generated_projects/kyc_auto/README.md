# KYC Auto

AI-assisted automotive and fleet compliance onboarding starter for driver, vehicle, and supplier risk assessment.

This folder is a sibling project bootstrap derived from the working `kyc-autopilot` engine. The executable code has been copied so the repo remains runnable immediately, while the framing in this folder is specialized for an automotive compliance pivot.

## What this project is

- A ready-to-run copy of the validated onboarding engine
- Reframed for `Vehicle, Driver, and Supplier Onboarding Compliance`
- Prepared for Azure Web App container deployment
- Seeded with its own environment defaults, Docker path, and startup scripts

## Domain Mapping

| Existing engine pattern | Automotive compliance target |
|---|---|
| Customer onboarding | Vehicle / driver / supplier onboarding |
| Sanctions screening | Recall, unsafe-party, and prohibited-supplier screening |
| PEP / jurisdiction risk | licensing, route, emissions-zone, and operating-region risk |
| Adverse media | accident history / violation history / safety incidents |
| Document analysis | license, insurance, inspection, MOT, permits, supplier certificates |
| KYC refresh | fleet reassessment cadence |
| Human review queue | fleet manager, safety, or compliance review |

## Current State

The copied codebase stays close to `kyc-autopilot` so you preserve a verified working baseline. Some internal module names and demo data still reflect the original onboarding engine. The specialization assets in this folder are:

- `initial_prompt.md`: detailed automotive project-generation prompt
- `README.md`: automotive compliance framing and runbook
- `Dockerfile`: single-port container image suitable for Azure Web App
- `start.sh` and `setup.sh`: project-specific bootstrap scripts
- `.env.example`: self-contained SQLite defaults

## Quick Start

```bash
cd /Users/ersa3094/Documents/compliance/kyc_auto
./setup.sh
./start.sh
```

Default local UI: `http://localhost:8505`

The starter defaults to:

```env
DATABASE_URL=sqlite+aiosqlite:///./kyc_auto.db
OFFLINE_DEMO_MODE=true
```

## Container / Azure Web App

Build locally:

```bash
docker build -t kyc-auto .
docker run -p 8000:8000 --env-file .env kyc-auto
```

The container starts the Streamlit web UI on the single `PORT` expected by Azure Web App. By default it listens on port `8000`.

## Suggested Next Specialization

The initial prompt in this folder is written for a fleet and supplier control plane with checks such as:

- NHTSA or recall-history screening
- driver license and certification validation
- insurance, MOT, inspection, and permit parsing
- route, geography, and emissions-zone risk
- fleet reassessment scheduling

## Core Stack

- Python 3.11+
- FastAPI
- Streamlit
- LangGraph
- SQLAlchemy
- Azure OpenAI
- Azure AI Document Intelligence
- pytest
- Docker

## Notes

- The LLM should remain assistive only. Deterministic rules should own blocking decisions.
- The original copied test suite is included so the baseline can still be validated quickly.
- If you decide to fully specialize this repo next, start with `initial_prompt.md`, `ui.py`, `src/policies`, and `src/tools`.

# Approve a case
python -m src.cli.app approve --id <application-id> --note "Verified manually"

# Export audit trail
python -m src.cli.app export-audit --id <application-id>
```

---

## Running Tests

```bash
source venv/bin/activate
pytest tests/ -v --tb=short
```

Test coverage includes:
- Sanctions hit flow
- PEP detection
- Missing documents routing
- Low-risk retail approval
- Corporate complexity review
- Confidence threshold routing
- Risk scoring engine
- API happy path and validation

---

## Decision Model

Every case produces:

| Field | Description |
|---|---|
| `outcome` | `APPROVE`, `REVIEW`, or `REJECT` |
| `risk_score` | 0–100 composite score |
| `risk_band` | `LOW`, `MEDIUM`, `HIGH`, or `VERY_HIGH` |
| `confidence_score` | 0.0–1.0 model confidence |
| `human_review_required` | Boolean flag |
| `reasons` | List of plain-English decision reasons |
| `triggered_rules` | Rule IDs that fired |
| `missing_documents` | Required docs not yet uploaded |
| `sanctions_hit` | Boolean |
| `pep_hit` | Boolean |
| `ai_summary` | LLM-generated case summary (assistive only) |

### Risk thresholds (configurable in `.env`)

```
RISK_SCORE_MEDIUM_THRESHOLD=25     → Standard / moderate risk posture
RISK_SCORE_HIGH_THRESHOLD=50       → Enhanced due diligence / review
RISK_SCORE_VERY_HIGH_THRESHOLD=75  → Very high risk / mandatory escalation
CONFIDENCE_THRESHOLD=0.90       → Below this → human review
```

The numeric score is an internal decision-support model. It is structured around EBA-style risk-factor buckets
customer, geographic, product/service, and delivery channel to support a proportionate, risk-based CDD approach.
It is not a claim that EBA/GL/2021/02 prescribes a single mandatory numeric score.

### KYC Refresh Periods

| Risk band | KYC refresh period |
|---|---|
| `LOW` | 5 years |
| `MEDIUM` | 3 years |
| `HIGH` | 2 years |
| `VERY_HIGH` | 1 year |

---

## Business Rules

| Rule | Trigger | Action |
|---|---|---|
| RULE-001 | Sanctions match | Mandatory human review |
| RULE-002 | PEP match | Enhanced due diligence, review |
| RULE-003 | Adverse media (high) | Human review |
| RULE-004 | Missing critical documents | Cannot approve, review |
| RULE-005 | Document data mismatch | Human review |
| RULE-006 | Address validation failed | Risk increase, review |
| RULE-007 | Complex corporate structure | Human review |
| RULE-008 | Confidence below threshold | Human review |
| RULE-009 | High-risk jurisdiction | Risk increase, review |

All rules are deterministic Python — no LLM involvement.

---

## Real-World Deployment

To move from demo to production:

| Component | Demo | Production |
|---|---|---|
| Database | SQLite | Azure Database for PostgreSQL |
| Sanctions data | Mock JSON | Refinitiv / Dow Jones / ComplyAdvantage |
| PEP data | Mock JSON | Licensed screening provider |
| Document analysis | Mock extraction | Azure AI Document Intelligence (live) |
| LLM summary | Fallback text | Azure OpenAI GPT-4o |
| Document storage | Local | Azure Blob Storage |
| Secrets | `.env` file | Azure Key Vault |
| Deployment | Local | Azure Container Apps |
| Notifications | Teams webhook | Azure Logic Apps / Power Automate |

Set `OFFLINE_DEMO_MODE=false` and provide real Azure credentials to switch to live mode.

---

## Security Notes

- PII fields are masked in all audit logs before persistence
- Secrets are loaded from environment variables, never hardcoded
- Azure Key Vault integration available (`USE_KEY_VAULT=true`)
- The LLM is never used for sanctions matching or final decisions
- All reviewer overrides are captured with actor, reason, and timestamp
- Audit trail supports case replay and forensic review

---

## Compliance Positioning

This project is engineered to align with:

- **GDPR** — data minimisation, PII masking, audit trail
- **DORA** — resilience, traceability, reproducible decisions
- **AML/KYC** — sanctions screening, PEP checks, human-in-the-loop review, override tracking
- **EU AI Act** — human oversight, explainability, confidence thresholds, no autonomous high-risk decisions

> This is an engineering-aligned control mapping for demo purposes. It is not a formal legal certification. Regulated production deployment requires validated data sources, legal review, and compliance sign-off.

---

## Limitations

- Mock data sources are synthetic and not suitable for real screening
- Document extraction in offline mode returns simulated fields
- AI summaries are assistive only and must not be used as the sole basis for decisions
- SQLite is not suitable for production workloads
- No authentication or authorisation layer in the current demo UI

---

## Project Structure

```
kyc-autopilot/
├── ui.py                          Streamlit demo UI
├── src/
│   ├── main.py                    FastAPI app entry point
│   ├── config.py                  Settings and env config
│   ├── agents/
│   │   ├── kyc_graph.py           LangGraph workflow definition
│   │   ├── decision_agent.py      Graph node implementations
│   │   └── summarizer_agent.py    Azure OpenAI summary generation
│   ├── workflows/
│   │   └── onboarding_workflow.py Full workflow orchestrator
│   ├── tools/                     Screening and scoring tools
│   ├── policies/                  Business rules and thresholds
│   ├── models/                    SQLAlchemy ORM models
│   ├── storage/                   DB engine, repositories, seed
│   ├── audit/                     Audit logger and PII masking
│   ├── api/                       FastAPI route handlers
│   └── cli/                       Typer CLI commands
├── mock_data/                     Synthetic screening datasets
├── tests/                         pytest test suite
└── examples/                      Sample application JSON files
```


# # #  calisiyor
 
 # # next

 Real-world deployment path:

The architecture is already production-aligned. Here's what you'd swap out:

Demo (now)	Production
SQLite	Azure Database for PostgreSQL
Mock sanctions JSON	Refinitiv World-Check / Dow Jones / ComplyAdvantage API
Mock PEP JSON	Same commercial screening provider
Offline document analysis	Azure AI Document Intelligence (already wired in, just set OFFLINE_DEMO_MODE=false)
LLM fallback summary	Azure OpenAI GPT-4o (already wired, just set your key)
Local file storage	Azure Blob Storage for document uploads
Streamlit UI	Replace with React/Next.js frontend calling the FastAPI backend
Manual Teams webhook	Azure Logic Apps or Power Automate for notification routing
Single process	Azure Container Apps with autoscaling
The key compliance steps before going live:

Legal review of decision logic against your jurisdiction's AML/KYC regulations
Validated data sources (sanctions/PEP lists must be licensed and regularly updated)
Model risk management review of the AI summary component
Penetration test + DPIA (Data Protection Impact Assessment) for GDPR
Audit trail retention policy (typically 5-7 years for AML records)
