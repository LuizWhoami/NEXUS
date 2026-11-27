# NEXUS Intelligence — Metodologia do Analytics Engine

## 1. Princípios de Cálculo
- **Centralização no Backend:** Nenhum indicador financeiro, comercial ou estatístico é calculado no frontend. Todos os valores são derivados diretamente das tabelas normalizadas no backend usando precisão decimal (`NUMERIC`).
- **Separação Competência vs. Caixa:**
  - **Regime de Competência (`accrual_date`):** Mede o desempenho econômico (Receita Bruta, Receita Líquida, Despesas, Resultado Operacional e Margens) no momento do fato gerador, independentemente de pagamento.
  - **Regime de Caixa (`settlement_date`):** Mede a liquidez efetiva (Entradas Recebidas, Saídas Pagas e Fluxo de Caixa Líquido) apenas sobre transações com status `PAID`.
  - **Posição Aberta:** Títulos `PENDING` e `OVERDUE` compõem `Contas a Receber` (receitas) e `Contas a Pagar` (despesas).

## 2. Fórmulas dos Indicadores Financeiros
- **Receita Líquida:** `Receita Bruta - Descontos Concedidos - Estornos`
- **Resultado Operacional:** `Receita Líquida - Despesas Totais`
- **Margem Operacional (%):** `(Resultado Operacional / Receita Líquida) * 100` (retorna `null` se Receita Líquida <= 0)
- **Fluxo de Caixa Líquido:** `Entradas Liquidadas (PAID) - Saídas Liquidadas (PAID)`
- **Ponto de Equilíbrio Estimado:** Cobertura mínima das despesas incorridas no período (`Despesas Totais` quando não há segregação explícita entre custos fixos e variáveis).

## 3. Indicadores Comerciais e Guarda de Taxa de Conversão
- **Ticket Médio:** `Total de Vendas Líquidas Concluídas / Volume de Pedidos Concluídos`
- **Taxa de Conversão:** Calculada exclusivamente quando a base possui registros de funil/oportunidades (`PENDING` ou `CANCELLED`) além de `COMPLETED`. Quando apenas vendas concluídas são importadas, o sistema retorna `null` e explica a limitação.

## 4. Segmentação RFM e Guarda de LTV
- Cada organização configura sua janela comercial (`CustomerCycleConfig`):
  - `expected_repurchase_days` (padrão: 30 dias)
  - `at_risk_days` (padrão: 60 dias)
  - `inactive_days` (padrão: 120 dias)
- Um cliente nunca é classificado como inativo antes de ultrapassar `inactive_days`.
- **Lifetime Value (LTV) Estimado:** Exige histórico mínimo observado (`min_history_days_for_ltv`, padrão 90 dias). Abaixo desse limite, o indicador é sinalizado com `ltv_is_reliable = false`.
