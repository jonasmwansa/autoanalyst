# AutoAnalyst — Full Stack Architecture

## Stack
- **Backend**: Django 4.2, django-tenants, DRF, SimpleJWT, allauth
- **Frontend**: React 18, Tailwind CSS, Zustand, React Query
- **DB**: PostgreSQL (schema-per-tenant)
- **Queue**: Celery + Redis (async pipeline execution)
- **Storage**: S3 / local (file uploads)

## Backend Apps
| App | Responsibility |
|-----|---------------|
| `tenants` | Tenant/org management, schema routing, subscriptions |
| `users` | Custom user, JWT auth, Google/GitHub social login |
| `pipeline` | Dataset, PipelineRun, StageResult, Finding, ExecutiveSummary |
| `connectors` | DataSource configs: CSV/Excel, DB, API, Google Sheets |
| `core` | Abstract base models, mixins, shared utils |

## Frontend Pages
| Route | Page |
|-------|------|
| `/login` | Auth (JWT + Social) |
| `/register` | Org + user signup |
| `/dashboard` | Overview of runs, datasets |
| `/connectors` | Manage data sources |
| `/pipeline/new` | Create & run pipeline |
| `/pipeline/:id` | Results viewer (5 stages) |
| `/settings` | Org/user/billing settings |

## Tenant Isolation Strategy
- **django-tenants**: Each org gets its own Postgres schema
- Public schema: `tenants`, subscription data
- Tenant schemas: `users`, `pipeline`, `connectors`, all data
- Subdomain routing: `acme.autoanalyst.io`

## Local LLM (Privacy-First) Setup
1. In backend environment, run:
   - PowerShell: `backend\setup_local_llm.ps1`
   - Bash: `bash backend/setup_local_llm.sh`
2. Download a quantized model (e.g. LLaMA 2 7B q4_0) and set `LOCAL_LLM_MODEL_PATH` in `backend/.env`.
3. Create pipeline run with `ai_model=local-llama` (default `local-deterministic` for strict rules).
4. For external API fallback, set `ai_model=gpt-4o` and `OPENAI_API_KEY`.
