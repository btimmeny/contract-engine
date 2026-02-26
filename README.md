# Contract Engine

Contract lifecycle engine for ERP with Microsoft Fabric integration.

Manages the full lifecycle of business contracts — creation, approval workflows, amendments, pricing, obligations, and compliance — with data persistence to Microsoft Fabric Lakehouse for analytics via Power BI and Data Activator.

## Architecture

```
┌─────────────────────────────────────────────────────────────────┐
│                     FastAPI REST API                            │
│                                                                 │
│  /contracts    /clauses    /pricing    /approvals    /reports   │
│  /parties      /obligations            /fabric                  │
└──────────────────────────┬──────────────────────────────────────┘
                           │
          ┌────────────────┼────────────────┐
          ▼                ▼                ▼
┌──────────────┐  ┌──────────────┐  ┌──────────────────┐
│   Engine     │  │  Data Store  │  │ Event Publisher   │
│              │  │              │  │                   │
│ • Lifecycle  │  │ • In-memory  │  │ • In-memory log   │
│ • Pricing    │  │ • OneLake    │  │ • OneLake sync    │
│ • Rules      │  │   sync       │  │                   │
│ • Templates  │  │              │  │                   │
│ • Workflows  │  │              │  │                   │
└──────────────┘  └──────┬───────┘  └────────┬──────────┘
                         │                   │
                         ▼                   ▼
              ┌──────────────────────────────────────┐
              │       Microsoft Fabric                │
              │                                       │
              │  ┌───────────┐  ┌──────────────────┐  │
              │  │ OneLake   │  │ SQL Analytics    │  │
              │  │ (ADLS)    │  │ Endpoint         │  │
              │  └───────────┘  └──────────────────┘  │
              │                                       │
              │  ┌───────────┐  ┌──────────────────┐  │
              │  │ Lakehouse │  │ Power BI /       │  │
              │  │ Delta     │  │ Data Activator   │  │
              │  │ Tables    │  │                  │  │
              │  └───────────┘  └──────────────────┘  │
              └──────────────────────────────────────┘
```

## Features

### Contract Lifecycle Management
- **State machine**: Draft → Under Review → Approved → Active → Amended → Expired → Terminated
- Validated transitions with audit trail
- Amendment support with version history

### Contract Types
Sales, Purchase, Service, Master Agreement, Framework, NDA, SLA

### Pricing Engine
- Base pricing with volume tiers (quantity breaks)
- Discount types: percentage, fixed, early payment, volume, loyalty, promotional
- Date-aware discount validation
- Payment terms (Net 30/60/90, milestone, installment)

### Clause & Template Engine
- Reusable clause library with versioning
- Contract templates composed from clauses
- `{{variable}}` substitution with validation
- Mandatory vs optional clauses per contract type

### Approval Workflows
- Multi-step sequential approval chains
- Threshold-based routing by contract value
- Approve / Reject / Delegate decisions
- Enforced step ordering

### Compliance & Rules
- Required field validation
- Date consistency checks
- Value threshold warnings
- Conflict detection (overlapping contracts)
- Type-specific rules

### Obligation & Milestone Tracking
- Deliverable milestones with due dates
- Payment schedules tied to milestones
- SLA metric tracking
- Overdue detection

### Microsoft Fabric Integration
- **OneLake**: Contract data synced as JSON to Lakehouse Delta table directories
- **Lakehouse REST API**: Table management, SQL queries, workspace info
- **Azure Identity**: Service principal or managed identity authentication
- **Event logging**: Contract events written to OneLake for Data Activator triggers
- **Configurable**: All Fabric settings via environment variables; works without Fabric in dev mode

### Audit Trail
- Immutable log of all changes, transitions, and approvals
- Actor tracking (who did what, when)
- Previous/new value capture for diffs

## Setup

```bash
# Clone the repo
git clone https://github.com/btimmeny/contract-engine.git
cd contract-engine

# Create virtual environment
python -m venv .venv
source .venv/bin/activate

# Install dependencies
pip install -r requirements.txt

# For development (includes pytest, ruff)
pip install -r requirements-dev.txt

# Configure environment
cp .env.example .env
# Edit .env with your Azure/Fabric credentials (optional for local dev)
```

## Run

```bash
# Start the API server
uvicorn app:app --host 0.0.0.0 --port 8000 --reload

# Swagger docs at http://localhost:8000/docs
```

## Test

```bash
pytest -v
```

## Lint

```bash
ruff check .
ruff format --check .
```

## API Endpoints

### Contracts
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/contracts` | Create a new contract |
| `GET` | `/contracts` | List contracts (filter by status, type) |
| `GET` | `/contracts/{id}` | Get contract details |
| `PATCH` | `/contracts/{id}` | Update draft contract |
| `DELETE` | `/contracts/{id}` | Delete draft contract |
| `POST` | `/contracts/{id}/transition` | Change contract status |
| `GET` | `/contracts/{id}/transitions` | Get valid next statuses |
| `POST` | `/contracts/{id}/validate` | Run validation rules |
| `POST` | `/contracts/{id}/amend` | Create amendment |
| `GET` | `/contracts/{id}/amendments` | List amendments |

### Parties
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/parties` | Create party |
| `GET` | `/parties` | List parties |
| `GET` | `/parties/{id}` | Get party |
| `PATCH` | `/parties/{id}` | Update party |
| `DELETE` | `/parties/{id}` | Deactivate party |

### Clauses & Templates
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/clauses` | Create clause |
| `GET` | `/clauses` | List clauses |
| `PATCH` | `/clauses/{id}` | Update clause |
| `POST` | `/clauses/templates` | Create template |
| `GET` | `/clauses/templates` | List templates |
| `POST` | `/clauses/templates/{id}/render` | Render template |

### Pricing
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/pricing/schedules` | Create price schedule |
| `GET` | `/pricing/schedules` | List schedules |
| `POST` | `/pricing/schedules/{id}/calculate` | Calculate price |
| `POST` | `/pricing/payment-terms` | Create payment terms |

### Approvals
| Method | Path | Description |
|--------|------|-------------|
| `POST` | `/approvals` | Create approval chain |
| `GET` | `/approvals/{id}` | Get chain details |
| `POST` | `/approvals/{id}/decide` | Submit decision |
| `POST` | `/approvals/{id}/cancel` | Cancel chain |

### Reports & Events
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/reports/dashboard` | Summary dashboard |
| `GET` | `/reports/search` | Search contracts |
| `GET` | `/reports/audit-trail/{id}` | Audit trail for entity |
| `GET` | `/reports/events` | List contract events |

### Fabric Admin
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/fabric/status` | Check Fabric config |
| `GET` | `/fabric/lakehouse/info` | Lakehouse metadata |
| `GET` | `/fabric/lakehouse/tables` | List Lakehouse tables |
| `POST` | `/fabric/sql` | Run SQL query |

### Health
| Method | Path | Description |
|--------|------|-------------|
| `GET` | `/health` | Health check |

## Fabric Configuration

Set these environment variables to enable Fabric integration:

| Variable | Description |
|----------|-------------|
| `USE_FABRIC` | Set to `true` to enable Fabric sync |
| `AZURE_TENANT_ID` | Azure AD tenant ID |
| `AZURE_CLIENT_ID` | Service principal client ID |
| `AZURE_CLIENT_SECRET` | Service principal secret |
| `FABRIC_WORKSPACE_ID` | Fabric workspace ID |
| `FABRIC_LAKEHOUSE_ID` | Lakehouse item ID |
| `FABRIC_SQL_ENDPOINT` | SQL analytics endpoint URL |
| `ONELAKE_ACCOUNT_NAME` | OneLake account (default: `onelake`) |

When `USE_FABRIC=false` (default), the engine runs fully in-memory — no Azure credentials needed.

## License

MIT
