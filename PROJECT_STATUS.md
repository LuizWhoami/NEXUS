# NEXUS Intelligence — Project Status

**Versão:** 0.1.0-alpha
**Fase Atual:** Fase 01 — Foundation (Execução Local Django + React)
**Última Atualização:** 2026-11-25

## Progresso das Fases

| Fase | Nome | Status | Critério de Conclusão |
| :--- | :--- | :--- | :--- |
| 00 | Arquitetura & Blueprint | Concluída | Arquitetura, ERD, riscos, plano de testes e estrutura definidos |
| 01 | Foundation | Em Andamento | Django + RLS/TenantManager, Auth JWT, Multi-tenancy e Design System |
| 02 | Data Hub | Pendente | Upload CSV/XLSX, mapeamento, idempotência e Data Quality Score |
| 03 | Analytics Engine | Pendente | Indicadores financeiros (competência/caixa), comerciais e RFM |
| 04 | Intelligence Dashboard | Pendente | Overview, Financial, Customer e Performance Intelligence |
| 05 | Predictive & Anomalies | Pendente | Séries temporais, backtesting, anomalias e Insights Engine |
| 06 | NEXUS AI | Pendente | Assistente agnóstico de LLM com ferramentas analíticas auditáveis |
| 07 | Production | Pendente | Hardening, E2E Playwright, backups e deploy produtivo |

## Decisões Arquiteturais Registradas (ADRs)
- **ADR-001 (Monólito Modular):** Backend organizado em apps Django independentes por domínio (`core`, `identity`, `data_hub`, `business`, `analytics`, `intelligence`, `predictive`, `ai_assistant`, `notifications`).
- **ADR-002 (Multi-Tenancy em Dupla Camada):** Isolamento lógico via `TenantManager` (ativo em qualquer banco) + isolamento físico via PostgreSQL Row-Level Security (`SET LOCAL app.current_org_id`) quando `DB_ENGINE=postgresql`.
- **ADR-003 (Competência vs. Caixa):** Separação explícita entre `accrual_date` (fato gerador) e `settlement_date` (liquidação financeira efetiva).
- **ADR-004 (Firewall de IA):** O assistente NEXUS AI não gera nem executa SQL; consome apenas ferramentas analíticas internas tipadas e escopadas à organização autenticada.
