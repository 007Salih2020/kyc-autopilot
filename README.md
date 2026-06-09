# KYC Autopilot

AI-assisted KYC / AML onboarding platform for banking demo, lab, and internal innovation environments.

Combines deterministic compliance rules, Azure AI services, and a human-in-the-loop review workflow to simulate how a real KYC analyst works during customer onboarding.

---

## What it does

- Ingests retail and SME/corporate onboarding applications
- Captures operational onboarding metadata such as branch code and teller / creator ID
- Runs sanctions, PEP, adverse media, address, and company registry checks
- Analyses uploaded documents via Azure AI Document Intelligence
- Calculates a risk score and confidence score
- Produces a decision: `APPROVE`, `REVIEW`, or `REJECT`
- Routes uncertain or high-risk cases to a human review queue
- Generates an AI-assisted plain-English case summary (Azure OpenAI)
- Logs a complete, masked audit trail for every workflow step

> This system is decision support, not autonomous approval. All high-risk and low-confidence cases require human sign-off.

---

## Architecture

```
Streamlit UI  ──►  Onboarding Workflow  ──►  LangGraph KYC Pipeline
                                                    │
                    ┌───────────────────────────────┤
                    │                               │
              Screening Tools              Document Analysis
              - Sanctions check            - Azure Doc Intelligence
              - PEP check                  - Field extraction
              - Adverse media              - Mismatch validation
              - Address validation
              - Company registry
                    │
              Rules Engine (deterministic)
              - Risk scoring
              - Confidence scoring
              - Recommendation builder
                    │
              Decision  ──►  Audit Log  ──►  Review Queue
                    │
              AI Summary (Azure OpenAI — assistive only)
```

**Key principle:** The LLM is never used for sanctions matching, rule evaluation, or final decisions. It only generates plain-English summaries for human reviewers.

---

## Tech Stack

- Python 3.11+
- FastAPI (REST API)
- Streamlit (demo UI)
- LangGraph (workflow orchestration)
- SQLAlchemy + SQLite (dev) / PostgreSQL (production)
- Azure OpenAI (GPT-4o for summaries)
- Azure AI Document Intelligence (document extraction)
- Azure Key Vault (secrets management)
- structlog (structured audit logging)
- pytest (test suite)
- Docker + docker-compose

---

## Quick Start

### 1. Clone and set up

```bash
git clone <repo-url>
cd kyc-autopilot
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

### 2. Configure environment

```bash
cp .env.example .env
```

Edit `.env` with your values:

```env
AZURE_OPENAI_API_KEY=your-key
AZURE_OPENAI_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_OPENAI_DEPLOYMENT=gpt-4o
AZURE_DOCUMENT_INTELLIGENCE_ENDPOINT=https://your-resource.cognitiveservices.azure.com/
AZURE_DOCUMENT_INTELLIGENCE_KEY=your-key
DATABASE_URL=sqlite+aiosqlite:///./kyc_autopilot.db
OFFLINE_DEMO_MODE=true
```

Set `OFFLINE_DEMO_MODE=true` to skip Azure calls and use mock data locally.

### 3. Start the UI

```bash
./start.sh
```

Or manually:

```bash
source venv/bin/activate
streamlit run ui.py --server.port 8501
```

Open http://localhost:8501

### 4. Seed demo data

Click **🌱 Seed Demo Data** in the sidebar. This loads 4 pre-built demo cases:

| Reference | Type | Scenario |
|---|---|---|
| KYC-DEMO-RETAIL-001 | Retail | Low risk — Alice Green |
| KYC-DEMO-PEP-001 | Retail | PEP match — James Thornton |
| KYC-DEMO-SANCTIONS-001 | Retail | Sanctions hit — Viktor Petrov |
| KYC-DEMO-CORP-001 | Corporate | Complex structure — ACME Solutions |

Click **▶ Run KYC** on any case to execute the full workflow.

### Retail onboarding fields

The retail onboarding form supports:
- email address
- phone number
- current and former nationalities
- tax residencies
- branch code
- teller / creator identifier
- purpose of account
- onboarding channel
- PEP declaration
- FATCA / CRS self-certification inputs

### SME / Corporate onboarding fields

The SME / corporate onboarding form supports:
- company legal name
- registration number
- country of incorporation
- industry type
- number of employees
- annual turnover / revenue in EUR equivalent
- derived enterprise size classification

The enterprise size classification in this demo follows the EU SME standard in
Commission Recommendation 2003/361/EC, which is a practical fit for this EBA-oriented banking workflow.

---

## Docker

```bash
docker-compose up --build
```

Access at http://localhost:8501

---

## API

Start the FastAPI server:

```bash
uvicorn src.main:app --reload --port 8000
```

OpenAPI docs at http://localhost:8000/docs

### Key endpoints

```
POST   /applications                    Submit new application
POST   /applications/{id}/documents     Upload document
POST   /applications/{id}/run           Trigger KYC workflow
GET    /applications/{id}               Get application + decision
GET    /applications/{id}/decision      Get decision detail
POST   /applications/{id}/review        Submit reviewer override
GET    /audit/{id}                      Get full audit trail
```

### Example: submit a retail application

```bash
curl -X POST http://localhost:8000/applications \
  -H "Content-Type: application/json" \
  -d '{
    "application_type": "retail",
    "applicant_data": {
      "full_name": "Alice Green",
      "date_of_birth": "1990-05-20",
      "nationality": "GB",
      "postcode": "BS11AA"
    },
    "submitted_by": "ops-user@bank.com"
  }'
```

---

## CLI

```bash
# Submit an application from file
python -m src.cli.app submit --file examples/retail_applicant.json

# Run KYC workflow
python -m src.cli.app run --id <application-id>

# View review queue
python -m src.cli.app review-queue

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
