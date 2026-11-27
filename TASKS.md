# NEXUS Intelligence — Master Task Backlog

## Fase 00 — Planejamento e Arquitetura (Concluída)
- [x] Arquitetura definitiva, ERD, riscos técnicos, plano de testes e estrutura de diretórios

## Fase 01 — Foundation (Concluída)
- [x] Django + TenantContext/RLS + JWT Auth + Organizações + Design System Dark/Emerald

## Fase 02 — Data Hub (Concluída)
- [x] Ingestão CSV/XLSX/Manual/API, mapeamento, idempotência, `DQS-v1.0` e Wizard UI

## Fase 03 — Analytics Engine (Concluída)
- [x] Modelos e calculadores financeiros (Competência/Caixa), comerciais, RFM e testes aprovados

## Fase 04 — Intelligence Dashboard (Concluída)
- [x] Apache ECharts (`NexusChart`) e barra de filtros temporais/categoria com exportação CSV
- [x] `OverviewPage`, `FinancialPage` (Competência vs. Caixa e Simulador), `CustomersPage` (RFM configurável) e `PerformancePage` (Produtos/Serviços e Metas)

## Fase 05 — Predictive Engine, Anomalies & Insights (Próxima)
- [ ] Modelar `ForecastRun`, `AnomalyAlert` e `InsightCard` em `apps.predictive`
- [ ] Implementar modelos de séries temporais (Média Móvel, Suavização Exponencial, Holt-Winters e Regressão) com walk-forward backtesting (`MAE`, `RMSE`, `sMAPE`) e intervalos de confiança
- [ ] Implementar detecção de anomalias (Robust Z-Score / MAD, IQR, comparação móvel e regras de negócio)
- [ ] Implementar Insights Engine com deduplicação e fluxo de status (`NEW`, `VIEWED`, `RESOLVED`, `DISMISSED`)
- [ ] Construir páginas `PredictivePage`, `AnomaliesPage` e `InsightsPage` no frontend
