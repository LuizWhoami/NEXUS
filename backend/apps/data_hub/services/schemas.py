from dataclasses import dataclass, field


@dataclass(frozen=True)
class FieldSpec:
    key: str
    label: str
    field_type: str  # "string" | "date" | "decimal" | "enum" | "email"
    required: bool = False
    description: str = ""
    allowed_values: tuple[str, ...] = ()
    aliases: tuple[str, ...] = field(default_factory=tuple)


DOMAIN_SCHEMAS: dict[str, tuple[FieldSpec, ...]] = {
    "TRANSACTIONS": (
        FieldSpec(
            key="external_id",
            label="ID da Transação",
            field_type="string",
            required=False,
            description="Identificador único na origem para controle de idempotência (gerado via hash se ausente).",
            aliases=("id", "codigo", "code", "transaction_id", "id_transacao", "lancamento", "documento"),
        ),
        FieldSpec(
            key="entry_type",
            label="Tipo (Receita / Despesa)",
            field_type="enum",
            required=True,
            description="Natureza do lançamento: REVENUE (Receita) ou EXPENSE (Despesa).",
            allowed_values=("REVENUE", "EXPENSE"),
            aliases=("tipo", "type", "entry_type", "natureza", "movimento", "operacao"),
        ),
        FieldSpec(
            key="amount",
            label="Valor",
            field_type="decimal",
            required=True,
            description="Valor financeiro do lançamento (positivo).",
            aliases=("valor", "amount", "total", "valor_total", "quantia", "value"),
        ),
        FieldSpec(
            key="accrual_date",
            label="Data de Competência",
            field_type="date",
            required=True,
            description="Data do fato gerador / emissão (regime de competência).",
            aliases=("data", "date", "accrual_date", "data_competencia", "competencia", "emissao", "data_emissao"),
        ),
        FieldSpec(
            key="settlement_date",
            label="Data de Liquidação (Caixa)",
            field_type="date",
            required=False,
            description="Data efetiva de pagamento/recebimento (regime de caixa).",
            aliases=("data_pagamento", "data_liquidacao", "settlement_date", "pagamento", "recebimento", "data_baixa"),
        ),
        FieldSpec(
            key="due_date",
            label="Data de Vencimento",
            field_type="date",
            required=False,
            description="Data prevista de vencimento para contas a pagar/receber.",
            aliases=("vencimento", "due_date", "data_vencimento"),
        ),
        FieldSpec(
            key="status",
            label="Status Financeiro",
            field_type="enum",
            required=False,
            description="PAID (Liquidado), PENDING (Pendente), OVERDUE (Vencido) ou CANCELLED (Cancelado).",
            allowed_values=("PAID", "PENDING", "OVERDUE", "CANCELLED"),
            aliases=("status", "situacao", "estado"),
        ),
        FieldSpec(
            key="category",
            label="Categoria",
            field_type="string",
            required=False,
            description="Centro de custo, plano de contas ou categoria gerencial.",
            aliases=("categoria", "category", "plano_contas", "centro_custo", "grupo"),
        ),
        FieldSpec(
            key="customer_name",
            label="Cliente / Contraparte",
            field_type="string",
            required=False,
            description="Nome do cliente ou fornecedor associado.",
            aliases=("cliente", "customer", "customer_name", "fornecedor", "nome_cliente", "pagador"),
        ),
        FieldSpec(
            key="description",
            label="Descrição",
            field_type="string",
            required=False,
            description="Histórico ou observação do lançamento.",
            aliases=("descricao", "description", "historico", "observacao", "detalhe"),
        ),
    ),
    "SALES": (
        FieldSpec(
            key="external_id",
            label="ID da Venda / Pedido",
            field_type="string",
            required=False,
            description="Número do pedido ou nota fiscal para idempotência.",
            aliases=("id", "pedido", "order_id", "sale_id", "id_venda", "nota", "nf"),
        ),
        FieldSpec(
            key="sold_at",
            label="Data da Venda",
            field_type="date",
            required=True,
            description="Data em que a venda foi realizada.",
            aliases=("data", "data_venda", "sold_at", "date", "dt_venda"),
        ),
        FieldSpec(
            key="gross_amount",
            label="Valor Bruto",
            field_type="decimal",
            required=True,
            description="Valor bruto da venda antes de descontos.",
            aliases=("valor_bruto", "gross_amount", "valor", "total", "amount", "receita_bruta"),
        ),
        FieldSpec(
            key="discount_amount",
            label="Desconto",
            field_type="decimal",
            required=False,
            description="Valor de desconto concedido (padrão 0.00).",
            aliases=("desconto", "discount", "discount_amount", "valor_desconto"),
        ),
        FieldSpec(
            key="net_amount",
            label="Valor Líquido",
            field_type="decimal",
            required=False,
            description="Valor líquido final (calculado como bruto - desconto se omitido).",
            aliases=("valor_liquido", "net_amount", "liquido", "receita_liquida"),
        ),
        FieldSpec(
            key="status",
            label="Status da Venda",
            field_type="enum",
            required=False,
            description="COMPLETED, PENDING, CANCELLED ou REFUNDED.",
            allowed_values=("COMPLETED", "PENDING", "CANCELLED", "REFUNDED"),
            aliases=("status", "situacao"),
        ),
        FieldSpec(
            key="customer_external_id",
            label="ID do Cliente",
            field_type="string",
            required=False,
            description="Identificador externo do cliente.",
            aliases=("cliente_id", "customer_id", "customer_external_id", "cod_cliente"),
        ),
        FieldSpec(
            key="customer_name",
            label="Nome do Cliente",
            field_type="string",
            required=False,
            description="Nome completo ou razão social do cliente.",
            aliases=("cliente", "customer", "customer_name", "nome_cliente"),
        ),
        FieldSpec(
            key="customer_email",
            label="E-mail do Cliente",
            field_type="email",
            required=False,
            description="E-mail do cliente para unificação de cadastro.",
            aliases=("email", "customer_email", "email_cliente"),
        ),
        FieldSpec(
            key="category",
            label="Categoria Comercial",
            field_type="string",
            required=False,
            description="Linha de produto ou categoria da venda.",
            aliases=("categoria", "category", "linha", "segmento"),
        ),
        FieldSpec(
            key="product_name",
            label="Produto / Serviço",
            field_type="string",
            required=False,
            description="Nome do produto ou serviço principal vendido.",
            aliases=("produto", "servico", "product", "product_name", "item"),
        ),
        FieldSpec(
            key="quantity",
            label="Quantidade",
            field_type="decimal",
            required=False,
            description="Quantidade vendida do item (padrão 1).",
            aliases=("quantidade", "qtd", "quantity", "qty"),
        ),
        FieldSpec(
            key="salesperson",
            label="Vendedor / Responsável",
            field_type="string",
            required=False,
            description="Colaborador responsável pela venda.",
            aliases=("vendedor", "salesperson", "representante", "consultor"),
        ),
        FieldSpec(
            key="channel",
            label="Canal de Venda",
            field_type="string",
            required=False,
            description="Canal de origem (ex.: E-commerce, Loja Física, Inside Sales).",
            aliases=("canal", "channel", "origem"),
        ),
    ),
    "CUSTOMERS": (
        FieldSpec(
            key="external_id",
            label="ID do Cliente",
            field_type="string",
            required=False,
            description="Código único do cliente no sistema de origem.",
            aliases=("id", "cliente_id", "customer_id", "external_id", "codigo"),
        ),
        FieldSpec(
            key="name",
            label="Nome / Razão Social",
            field_type="string",
            required=True,
            description="Nome do cliente.",
            aliases=("nome", "name", "cliente", "razao_social", "full_name"),
        ),
        FieldSpec(
            key="email",
            label="E-mail",
            field_type="email",
            required=False,
            description="Endereço de e-mail principal.",
            aliases=("email", "e-mail", "correio"),
        ),
        FieldSpec(
            key="document",
            label="CPF / CNPJ (Armazenado apenas como Hash LGPD)",
            field_type="string",
            required=False,
            description="Convertido imediatamente em hash SHA-256 com salt; nunca salvo em texto claro.",
            aliases=("cpf", "cnpj", "documento", "document", "cpf_cnpj"),
        ),
        FieldSpec(
            key="segment_tag",
            label="Segmento / Tag",
            field_type="string",
            required=False,
            description="Classificação comercial inicial.",
            aliases=("segmento", "segment", "tag", "perfil", "porte"),
        ),
    ),
}


def get_schema_definition(target_domain: str) -> list[dict]:
    specs = DOMAIN_SCHEMAS.get(target_domain, ())
    return [
        {
            "key": f.key,
            "label": f.label,
            "field_type": f.field_type,
            "required": f.required,
            "description": f.description,
            "allowed_values": list(f.allowed_values),
            "aliases": list(f.aliases),
        }
        for f in specs
    ]


def suggest_column_mapping(detected_columns: list[str], target_domain: str) -> dict[str, str]:
    """
    Sugere mapeamento automático comparando cabeçalhos normalizados com os aliases do domínio.
    Retorna {coluna_arquivo: campo_canonico}.
    """
    specs = DOMAIN_SCHEMAS.get(target_domain, ())
    alias_lookup: dict[str, str] = {}
    for spec in specs:
        alias_lookup[spec.key.lower()] = spec.key
        for alias in spec.aliases:
            alias_lookup[alias.lower()] = spec.key

    suggested: dict[str, str] = {}
    used_targets: set[str] = set()

    for col in detected_columns:
        normalized = col.strip().lower().replace(" ", "_")
        target = alias_lookup.get(normalized)
        if target and target not in used_targets:
            suggested[col] = target
            used_targets.add(target)

    return suggested
