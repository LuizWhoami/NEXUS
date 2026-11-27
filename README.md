# NEXUS Intelligence

**Understand your business. Predict what comes next.**
 
Plataforma SaaS multi-tenant de Business Intelligence, Análise Preditiva e Inteligência Estratégica orientada por dados reais.

## Stack Tecnológica (Execução Local Nativa)
- Backend: Python 3.12, Django 5.1, Django REST Framework, PostgreSQL 16 (com Row-Level Security) ou SQLite local, Celery.
- Data & ML: Pandas, NumPy, Statsmodels, Scikit-learn, OpenPyXL.
- Frontend: React 18, TypeScript, Vite, Tailwind CSS, shadcn/ui, TanStack Query, Zustand, Apache ECharts.

## Inicialização Rápida (Backend Django)
1. Copie `.env.example` para `.env`:
   cp .env.example .env
2. Crie e ative o ambiente virtual Python:
   python3 -m venv .venv
   source .venv/bin/activate
3. Instale as dependências e rode as migrações:
   pip install -r backend/requirements.txt
   python backend/manage.py migrate
   python backend/manage.py runserver
# NEXUS
