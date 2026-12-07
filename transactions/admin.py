from django.contrib import admin

from .models import (
    Category,
    CategoryRule,
    DuplicateReview,
    ImportBatch,
    Transaction,
    TransactionSource,
)


@admin.register(TransactionSource)
class TransactionSourceAdmin(admin.ModelAdmin):
    list_display = ("name", "code")


@admin.register(Category)
class CategoryAdmin(admin.ModelAdmin):
    list_display = ("name", "icon", "color")


@admin.register(CategoryRule)
class CategoryRuleAdmin(admin.ModelAdmin):
    list_display = ("keyword", "category", "user")
    list_filter = ("category",)
    search_fields = ("keyword",)


@admin.register(ImportBatch)
class ImportBatchAdmin(admin.ModelAdmin):
    list_display = ("filename", "user", "source", "status", "imported_rows", "created_at")
    list_filter = ("status", "source")


@admin.register(Transaction)
class TransactionAdmin(admin.ModelAdmin):
    list_display = (
        "timestamp", "user", "merchant", "amount", "txn_type",
        "category", "source", "is_duplicate_confirmed", "is_demo",
    )
    list_filter = ("txn_type", "category", "source", "is_duplicate_confirmed", "is_demo")
    search_fields = ("merchant", "description", "reference_number", "txn_id")


@admin.register(DuplicateReview)
class DuplicateReviewAdmin(admin.ModelAdmin):
    list_display = ("id", "user", "transaction", "possible_duplicate_of", "confidence", "status")
    list_filter = ("status",)