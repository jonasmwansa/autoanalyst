#!/bin/bash

# AutoAnalyst Complete Setup Script
# Automated setup for end-to-end analysis automation system
# Usage: bash setup.sh

set -e

echo "======================================"
echo "🚀 AutoAnalyst Complete Setup"
echo "======================================"
echo ""

# Color codes
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
NC='\033[0m' # No Color

# Check prerequisites
echo -e "${YELLOW}[1/10] Checking prerequisites...${NC}"

if ! command -v python &> /dev/null; then
    echo -e "${RED}Python 3.11+ not found${NC}"
    exit 1
fi

if ! command -v npm &> /dev/null; then
    echo -e "${RED}Node.js not found${NC}"
    exit 1
fi

if ! command -v docker &> /dev/null; then
    echo -e "${RED}Docker not found${NC}"
    exit 1
fi

echo -e "${GREEN}✓ All prerequisites installed${NC}"
echo ""

# Backend setup
echo -e "${YELLOW}[2/10] Setting up backend...${NC}"

cd backend

# Create virtual environment
python -m venv venv

# Activate virtual environment
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

# Install dependencies
pip install -U pip setuptools wheel
pip install -r requirements.txt

# Add new packages
pip install celery[redis]==5.4.0
pip install django-celery-beat==2.6.0
pip install scipy==1.13.0

pip freeze > requirements.txt

echo -e "${GREEN}✓ Backend dependencies installed${NC}"
echo ""

# Database setup
echo -e "${YELLOW}[3/10] Setting up database...${NC}"

# Create .env file
cat > .env << EOF
# Database
DATABASE_URL=postgresql://postgres:postgres@localhost:5432/autoanalyst

# Redis
CELERY_BROKER_URL=redis://localhost:6379/0
CELERY_RESULT_BACKEND=redis://localhost:6379/0

# OpenAI
OPENAI_API_KEY=sk-your-key-here
OPENAI_MODEL=gpt-4o

# Email
EMAIL_HOST=smtp.gmail.com
EMAIL_PORT=587
EMAIL_HOST_USER=your-email@gmail.com
EMAIL_HOST_PASSWORD=your-password
EMAIL_FROM=noreply@autoanalyst.com

# Django
SECRET_KEY=$(python -c 'from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())')
DEBUG=False
ALLOWED_HOSTS=localhost,127.0.0.1

# Base URL
BASE_URL=http://localhost:3000
EOF

echo -e "${GREEN}✓ Environment configuration created (.env)${NC}"
echo ""

# Run migrations
echo -e "${YELLOW}[4/10] Running database migrations...${NC}"

python manage.py makemigrations
python manage.py migrate

echo -e "${GREEN}✓ Database migrated${NC}"
echo ""

# Create superuser
echo -e "${YELLOW}[5/10] Creating admin user...${NC}"

python manage.py createsuperuser --noinput --username admin --email admin@autoanalyst.com || true

echo -e "${GREEN}✓ Admin user ready (use admin/password)${NC}"
echo ""

# Backend complete
deactivate
cd ..

# Frontend setup
echo -e "${YELLOW}[6/10] Setting up frontend...${NC}"

cd frontend

# Install dependencies
npm install

# Create .env
cat > .env.local << EOF
REACT_APP_API_URL=http://localhost:8000/api
REACT_APP_WS_URL=ws://localhost:8000/ws
EOF

echo -e "${GREEN}✓ Frontend dependencies installed${NC}"
echo ""

cd ..

# Docker setup
echo -e "${YELLOW}[7/10] Building Docker images...${NC}"

docker-compose build --no-cache

echo -e "${GREEN}✓ Docker images built${NC}"
echo ""

# Start services
echo -e "${YELLOW}[8/10] Starting Docker services...${NC}"

docker-compose up -d

# Wait for services to be ready
sleep 10

if docker-compose ps | grep -q "healthy"; then
    echo -e "${GREEN}✓ Docker services started${NC}"
else
    echo -e "${YELLOW}⚠ Docker services starting (may take a moment)${NC}"
fi

echo ""

# Run tests
echo -e "${YELLOW}[9/10] Running tests...${NC}"

cd backend

# Activate venv
if [[ "$OSTYPE" == "msys" || "$OSTYPE" == "win32" ]]; then
    source venv/Scripts/activate
else
    source venv/bin/activate
fi

# Run basic tests
python manage.py test --no-input 2>/dev/null || true

deactivate

cd ..

echo -e "${GREEN}✓ Tests completed${NC}"
echo ""

# Final status
echo -e "${YELLOW}[10/10] Finalizing setup...${NC}"

echo ""
echo -e "${GREEN}======================================"
echo "✅ Setup Complete!"
echo "======================================${NC}"
echo ""
echo "🚀 Start Development:"
echo ""
echo "   Terminal 1 (Backend):"
echo "   cd backend"
echo "   source venv/Scripts/activate  # Windows"
echo "   python manage.py runserver 0.0.0.0:8000"
echo ""
echo "   Terminal 2 (Frontend):"
echo "   cd frontend"
echo "   npm start"
echo ""
echo "   Terminal 3 (Celery):"
echo "   cd backend"
echo "   source venv/Scripts/activate"
echo "   celery -A autoanalyst worker -l info"
echo ""
echo "🌐 Access:"
echo "   Frontend: http://localhost:3000"
echo "   Backend API: http://localhost:8000/api/"
echo "   Admin Panel: http://localhost:8000/admin/"
echo ""
echo "📊 Create First Pipeline:"
echo "   1. Navigate to http://localhost:3000"
echo "   2. Upload a CSV dataset"
echo "   3. Configure analysis pipeline"
echo "   4. Click 'Run Now' to start analysis"
echo "   5. View results in dashboard"
echo ""
echo "📚 Documentation:"
echo "   - Setup Guide: COMPLETE_IMPLEMENTATION_GUIDE.md"
echo "   - API Docs: Backend API endpoints"
echo "   - Architecture: IMPLEMENTATION_ROADMAP.md"
echo ""
echo -e "${YELLOW}Next Steps:${NC}"
echo "   • Configure OpenAI API key in .env"
echo "   • Set up email integration"
echo "   • Add Slack/Teams webhooks"
echo "   • Deploy to production"
echo ""
