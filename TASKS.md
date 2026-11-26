# NEXUS Intelligence — Master Task Backlog

## Fase 00 — Planejamento e Arquitetura
- [x] Definir arquitetura definitiva (Monólito Modular + React Feature-Based)
- [x] Definir modelo de dados relacional (ERD) e estratégia PostgreSQL RLS
- [x] Mapear riscos técnicos e mitigações
- [x] Criar árvore de diretórios do projeto

## Fase 01 — Foundation (Execução Local Django)
### Bloco 1: Infraestrutura Local & Configuração Django
- [x] Configurar `.env.example`, `README.md`, `PROJECT_STATUS.md` e `TASKS.md`
- [ ] Configurar `backend/requirements.txt`, `backend/manage.py` e `backend/config/`
### Bloco 2: Backend Core, Multi-Tenancy e Identity
- [ ] Implementar `apps.core` (BaseModel UUID, TenantContext, RLS Middleware, AuditLog)
- [ ] Implementar `apps.identity` (User, Organization, Membership, Role, Invitation, JWT Auth)
- [ ] Criar e rodar testes de isolamento multi-tenant (2 organizações) com `pytest`
### Bloco 3: Frontend Foundation & Design System
- [ ] Configurar `frontend/package.json`, Vite, TypeScript, Tailwind CSS e tema Dark/Emerald
- [ ] Criar AppShell (Sidebar, Topbar, OrgSwitcher), Login, Registro e Onboarding

## Fase 02 — Data Hub
- [ ] Pipeline CSV/XLSX, mapeamento de colunas, idempotência e Data Quality Score

## Fase 03 — Analytics Engine
- [ ] Métricas financeiras (competência/caixa), comerciais e segmentação RFM

## Fase 04 — Intelligence Dashboard
- [ ] NEXUS Overview, Financial, Customer e Performance Intelligence com ECharts

## Fase 05 — Predictive Engine & Anomalies
- [ ] Séries temporais, walk-forward backtesting, detecção de anomalias e Insights Engine

## Fase 06 — NEXUS AI
- [ ] Camada agnóstica de LLM, ferramentas analíticas read-only e citações de evidências

## Fase 07 — Production
- [ ] Hardening, backups PostgreSQL, testes E2E e documentação final
