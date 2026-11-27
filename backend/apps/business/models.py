import hashlib
from decimal import Decimal
from django.conf import settings
from django.db import models
from apps.core.models import TenantAwareModel


def hash_pii_document(raw_doc: str | None) -> str:
    if not raw_doc:
        return ""
    cleaned = "".join(ch for ch in str(raw_doc).strip() if ch.isalnum()).upper()
    if not cleaned:
        return ""
    salted = f"{settings.PII_HASH_SALT}:{cleaned}".encode("utf-8")
    return hashlib.sha256(salted).hexdigest()


class Category(TenantAwareModel):
    class CategoryType(models.TextChoices):
        REVENUE = "REVENUE", "Receita"
        EXPENSE = "EXPENSE", "Despesa"
        PRODUCT = "PRODUCT", "Produto"
        SERVICE = "SERVICE", "Serviço"

    name = models.CharField(max_length=120)
    category_type = models.CharField(
        max_length=20,
        choices=CategoryType.choices,
        default=CategoryType.REVENUE,
    )
    description = models.CharField(max_length=255, blank=True, default="")

    class Meta:
        ordering = ["name"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "name", "category_type"],
                condition=models.Q(deleted_at__isnull=True),
                name="uq_business_category_org_name_type",
            )
        ]

    def __str__(self):
        return f"{self.name} ({self.category_type})"


class Customer(TenantAwareModel):
    data_source = models.ForeignKey(
        "data_hub.DataSource",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="customers",
    )
    external_id = models.CharField(max_length=128, blank=True, default="", db_index=True)
    name = models.CharField(max_length=180)
    email = models.EmailField(blank=True, default="", db_index=True)
    document_hash = models.CharField(max_length=64, blank=True, default="", db_index=True)
    segment_tag = models.CharField(max_length=80, blank=True, default="")
    first_purchase_at = models.DateField(null=True, blank=True)
    last_purchase_at = models.DateField(null=True, blank=True)

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "external_id"]),
            models.Index(fields=["organization", "last_purchase_at"]),
        ]

    def __str__(self):
        return self.name


class Product(TenantAwareModel):
    class ItemType(models.TextChoices):
        PRODUCT = "PRODUCT", "Produto"
        SERVICE = "SERVICE", "Serviço"

    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="products",
    )
    sku = models.CharField(max_length=80, blank=True, default="", db_index=True)
    name = models.CharField(max_length=180)
    item_type = models.CharField(
        max_length=20,
        choices=ItemType.choices,
        default=ItemType.PRODUCT,
    )
    unit_price = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))
    unit_cost = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))

    class Meta:
        ordering = ["name"]
        indexes = [
            models.Index(fields=["organization", "sku"]),
            models.Index(fields=["organization", "item_type"]),
        ]

    def __str__(self):
        return self.name


class Transaction(TenantAwareModel):
    """
    Movimentação financeira com distinção estrita entre:
    - Competência (accrual_date): data do fato gerador / emissão.
    - Caixa (settlement_date): data da liquidação financeira efetiva.
    """

    class EntryType(models.TextChoices):
        REVENUE = "REVENUE", "Receita"
        EXPENSE = "EXPENSE", "Despesa"

    class Status(models.TextChoices):
        PENDING = "PENDING", "Pendente"
        PAID = "PAID", "Liquidado"
        OVERDUE = "OVERDUE", "Vencido"
        CANCELLED = "CANCELLED", "Cancelado"

    data_source = models.ForeignKey(
        "data_hub.DataSource",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    import_job = models.ForeignKey(
        "data_hub.ImportJob",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="transactions",
    )
    external_id = models.CharField(max_length=128, db_index=True)
    source_hash = models.CharField(max_length=64, db_index=True)
    entry_type = models.CharField(max_length=20, choices=EntryType.choices, db_index=True)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.PAID,
        db_index=True,
    )
    amount = models.DecimalField(max_digits=15, decimal_places=2)
    accrual_date = models.DateField(db_index=True)
    due_date = models.DateField(null=True, blank=True, db_index=True)
    settlement_date = models.DateField(null=True, blank=True, db_index=True)
    description = models.CharField(max_length=255, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-accrual_date", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "data_source", "external_id"],
                condition=models.Q(deleted_at__isnull=True),
                name="uq_tx_org_source_external_id",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "entry_type", "accrual_date"]),
            models.Index(fields=["organization", "entry_type", "settlement_date"]),
            models.Index(fields=["organization", "status", "due_date"]),
        ]

    def __str__(self):
        return f"{self.entry_type} {self.amount} ({self.accrual_date})"


class SalesRecord(TenantAwareModel):
    class Status(models.TextChoices):
        COMPLETED = "COMPLETED", "Concluída"
        PENDING = "PENDING", "Pendente"
        CANCELLED = "CANCELLED", "Cancelada"
        REFUNDED = "REFUNDED", "Estornada"

    data_source = models.ForeignKey(
        "data_hub.DataSource",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_records",
    )
    import_job = models.ForeignKey(
        "data_hub.ImportJob",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_records",
    )
    customer = models.ForeignKey(
        Customer,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_records",
    )
    category = models.ForeignKey(
        Category,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_records",
    )
    external_id = models.CharField(max_length=128, db_index=True)
    source_hash = models.CharField(max_length=64, db_index=True)
    sold_at = models.DateField(db_index=True)
    gross_amount = models.DecimalField(max_digits=15, decimal_places=2)
    discount_amount = models.DecimalField(max_digits=15, decimal_places=2, default=Decimal("0.00"))
    net_amount = models.DecimalField(max_digits=15, decimal_places=2)
    status = models.CharField(
        max_length=20,
        choices=Status.choices,
        default=Status.COMPLETED,
        db_index=True,
    )
    salesperson = models.CharField(max_length=120, blank=True, default="")
    channel = models.CharField(max_length=80, blank=True, default="")
    metadata = models.JSONField(default=dict, blank=True)

    class Meta:
        ordering = ["-sold_at", "-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["organization", "data_source", "external_id"],
                condition=models.Q(deleted_at__isnull=True),
                name="uq_sale_org_source_external_id",
            )
        ]
        indexes = [
            models.Index(fields=["organization", "sold_at"]),
            models.Index(fields=["organization", "customer", "sold_at"]),
        ]

    def __str__(self):
        return f"Venda {self.external_id} - {self.net_amount}"


class SalesItem(TenantAwareModel):
    sales_record = models.ForeignKey(
        SalesRecord,
        on_delete=models.CASCADE,
        related_name="items",
    )
    product = models.ForeignKey(
        Product,
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="sales_items",
    )
    item_name = models.CharField(max_length=180)
    quantity = models.DecimalField(max_digits=15, decimal_places=4, default=Decimal("1.0000"))
    unit_price = models.DecimalField(max_digits=15, decimal_places=2)
    total_price = models.DecimalField(max_digits=15, decimal_places=2)

    class Meta:
        ordering = ["created_at"]

    def __str__(self):
        return f"{self.item_name} x {self.quantity}"
