from django.contrib import admin
from apps.business.models import Category, Customer, Product, SalesItem, SalesRecord, Transaction


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "category_type", "organization")


@admin.register(Customer)
class CustomerAdmin(admin.ModelAdmin):
    list_display = ("name", "email", "external_id", "last_purchase_at", "organization")


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ("name", "sku", "item_type", "unit_price", "organization")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = ("entry_type", "amount", "status", "accrual_date", "settlement_date", "organization")


@admin.register(SalesRecord)
class SalesRecordAdmin(admin.ModelAdmin):
    list_display = ("external_id", "sold_at", "net_amount", "status", "organization")


@admin.register(SalesItem)
class SalesItemAdmin(admin.ModelAdmin):
    list_display = ("item_name", "quantity", "unit_price", "total_price", "organization")
