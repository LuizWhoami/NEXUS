# NEXUS Intelligence — Metodologia de Ingestão e Qualidade de Dados (Data Hub)

## 1. Fluxo de Importação Auditável (11 Etapas)
1. **Upload:** Recebimento do arquivo (CSV ou XLSX, limite de 25 MB) com cálculo de SHA-256 (`file_hash`) e verificação de MIME/extensão.
2. **Identificação de Formato:** Detecção automática de delimitador (`;`, `,`, `\t`) e codificação (`UTF-8`, `UTF-8-SIG`, `Latin-1`) para CSV ou leitura de planilhas `.xlsx`.
3. **Análise de Colunas:** Extração dos cabeçalhos, tipo predominante inferido (data, número, texto, booleano) e taxa de preenchimento por coluna.
4. **Pré-visualização:** Exposição das primeiras 20 linhas brutas ao usuário antes de qualquer gravação operacional.
5. **Mapeamento de Campos:** Associação explícita entre colunas do arquivo e campos canônicos do domínio (`TRANSACTIONS`, `SALES`, `CUSTOMERS`), permitindo ignorar ou mapear colunas desconhecidas.
6. **Validação:** Checagem linha a linha de campos obrigatórios, formatos de data (`YYYY-MM-DD`, `DD/MM/YYYY`), valores numéricos (suportando padrão BR `1.234,56` e US `1234.56`) e regras de domínio.
7. **Identificação de Duplicidades:** Detecção tanto de duplicidades internas no mesmo arquivo quanto de registros já persistidos na mesma `DataSource` via `(organization_id, data_source_id, external_id)` e `row_hash`.
8. **Apresentação de Erros:** Exibição detalhada por linha e coluna. Quando há inconsistências, o job assume status `NEEDS_REVIEW` e bloqueia importação silenciosa.
9. **Confirmação Explícita:** O usuário escolhe confirmar apenas as linhas válidas e inéditas (`commit_valid_only=true`) ou corrigir o mapeamento/arquivo.
10. **Processamento Atômico:** Persistência transacional nas tabelas normalizadas (`Transaction`, `SalesRecord`, `Customer`) mantendo o vínculo com `RawRecord` e `ImportJob`.
11. **Relatório de Importação e Qualidade:** Geração do `DataQualityReport` com score detalhado e histórico imutável.

## 2. Fórmula do Data Quality Score (`DQS-v1.0`)
O índice varia de `0.00` a `100.00` e é composto por quatro dimensões ponderadas:

- **Completude (30%):** Proporção de campos obrigatórios preenchidos nas linhas analisadas.
- **Validade (35%):** Proporção de registros sem erros de tipagem (datas, valores monetários, categorias e status válidos).
- **Unicidade (20%):** Proporção de registros inéditos (não duplicados no arquivo nem na fonte de dados).
- **Consistência (15%):** Coerência lógica entre campos (ex.: `net_amount <= gross_amount`, `settlement_date >= accrual_date` quando liquidado, valores positivos).

Fórmula:
DQS = (0.30 * Completude) + (0.35 * Validade) + (0.20 * Unicidade) + (0.15 * Consistência)
