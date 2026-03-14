# AutoAnalyst — Project Setup Guide

## Quick Start

### Prerequisites
- Docker & Docker Compose (recommended)
- Python 3.11+ (for local development)
- Node.js 20+ (for frontend development)
- PostgreSQL 16+ (if not using Docker)
- Redis (if not using Docker)

### Option 1: Docker Compose (Recommended)

```bash
# Copy environment file
cp backend/.env.example backend/.env
# Edit backend/.env with your settings

# Start all services
docker-compose up -d

# Run migrations
docker-compose exec backend python manage.py migrate_schemas --shared

# Create a tenant (optional)
docker-compose exec backend python manage.py shell

# Access services
# Frontend: http://localhost:5173
# Backend API: http://localhost:8000
# API Docs: http://localhost:8000/api/docs/
```

### Option 2: Local Development

#### Backend Setup

```bash
cd backend

# Create virtual environment
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Set up environment
cp .env.example .env
# Edit .env with your database and API keys

# Apply migrations
python manage.py migrate_schemas --shared

# Create superuser (optional)
python manage.py createsuperuser

# Run development server
python manage.py runserver
```

#### Frontend Setup

```bash
cd frontend

# Install dependencies
npm install

# Run development server
npm run dev
```

#### Celery Worker (async tasks)

```bash
cd backend

# In a new terminal
celery -A autoanalyst worker -l info
```

#### Celery Beat (scheduled tasks)

```bash
cd backend

# In a new terminal
celery -A autoanalyst beat -l info --scheduler django_celery_beat.schedulers:DatabaseScheduler
```

## Project Structure

- **backend/** — Django REST API
  - `autoanalyst/` — Main project settings
  - `tenants/` — Multi-tenant management
  - `users/` — Authentication & user management
  - `pipeline/` — Data pipeline engine & execution
  - `connectors/` — Data source integrations
  - `core/` — Shared models & utilities

- **frontend/** — React 18 + Vite
  - `src/components/` — Reusable UI components
  - `src/pages/` — Page/route components
  - `src/services/` — API client & integration
  - `src/store/` — Zustand state management
  - `src/hooks/` — React Query custom hooks

## Environment Variables

See `backend/.env.example` for all required environment variables:
- Django settings (SECRET_KEY, DEBUG, ALLOWED_HOSTS)
- Database credentials
- Redis URL
- Social auth credentials (Google, GitHub)
- AI provider API keys
- AWS S3 config (optional)

## Database Migrations

```bash
# Create migration
python manage.py makemigrations

# Apply migrations to all schemas
python manage.py migrate_schemas

# Apply to specific tenant
python manage.py migrate_schemas --schema=tenant_1
```

## Testing

```bash
# Backend tests
cd backend
python manage.py test

# Frontend tests
cd frontend
npm run test
```

## Useful Commands

```bash
# Django shell
python manage.py shell

# Create a new Django app
python manage.py startapp <app_name>

# Collect static files
python manage.py collectstatic

# Flush database
python manage.py flush

# View all API endpoints
python manage.py drf_spectacular
```

## Architecture Overview

This is a **schema-per-tenant** multi-tenant SaaS platform with:

- **Frontend**: React 18 + React Router for client-side routing
- **Backend**: Django + DRF with django-tenants for schema isolation
- **Async**: Celery + Redis for background job processing
- **Database**: PostgreSQL with separate schemas per tenant
- **State**: Zustand (frontend), Django ORM (backend)
- **API**: REST with JWT authentication

Each organization gets its own database schema with complete data isolation.

## Deployment

See Docker images and docker-compose for containerization. For production:
1. Use environment-specific .env files
2. Set DEBUG=False
3. Configure proper ALLOWED_HOSTS
4. Use strong SECRET_KEY
5. Set up proper database backups
6. Use gunicorn instead of development server
7. Configure CDN for static files / S3 for uploads

## Support & Documentation

- API Docs: `/api/docs/` (via drf-spectacular)
- README.md — Architecture overview
- .env.example — Configuration reference

---

Happy coding! 🚀
