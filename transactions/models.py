from decimal import Decimal

from django.conf import settings
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import F, Q


class TransactionSource(models.Model):
    """Where a transaction came from: Google Pay, PhonePe, Paytm, Bank."""

    code = models.SlugField(unique=True)  # e.g. "gpay", "phonepe", "paytm", "bank"
    name = models.CharField(max_length=50, unique=True)

    def __str__(self):
        return self.name


class Category(models.Model):
    name = models.CharField(max_length=50, unique=True)
    icon = models.CharField(max_length=50, default="bi-tag")  # Bootstrap Icons class
    color = models.CharField(max_length=7, default="#64748b")  # hex colour for charts

    class Meta:
        verbose_name_plural = "categories"
        ordering = ["name"]

    def __str__(self):
        return self.name


class CategoryRule(models.Model):
    """
    A keyword -> category rule.
    user = empty  -> a global starter rule that applies to everybody.
    user = set    -> a personal rule created when the user corrects a category.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="category_rules",
    )
    keyword = models.CharField(max_length=100)
    category = models.ForeignKey(
        Category, on_delete=models.CASCADE, related_name="rules"
    )
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        constraints = [
            models.UniqueConstraint(
                fields=["user", "keyword"], name="unique_rule_keyword_per_user"
            ),
            # Databases treat NULL values as different from each other, so the rule
            # above does not stop duplicate GLOBAL rules (user empty). This one does.
            models.UniqueConstraint(
                fields=["keyword"],
                condition=Q(user__isnull=True),
                name="unique_global_rule_keyword",
            ),
        ]

    def __str__(self):
        owner = self.user.username if self.user else "global"
        return f"[{owner}] '{self.keyword}' -> {self.category}"


class ImportBatch(models.Model):
    """One uploaded file = one batch."""

    class Status(models.TextChoices):
        UPLOADED = "uploaded", "Uploaded"
        PREVIEWED = "previewed", "Previewed"
        IMPORTED = "imported", "Imported"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="import_batches"
    )
    source = models.ForeignKey(TransactionSource, on_delete=models.PROTECT)
    filename = models.CharField(max_length=255)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.UPLOADED
    )
    total_rows = models.PositiveIntegerField(default=0)
    imported_rows = models.PositiveIntegerField(default=0)
    skipped_rows = models.PositiveIntegerField(default=0)
    duplicate_rows = models.PositiveIntegerField(default=0)
    error_message = models.TextField(blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        verbose_name_plural = "import batches"
        ordering = ["-created_at"]

    def __str__(self):
        return f"{self.filename} ({self.source}) - {self.status}"


class TransactionQuerySet(models.QuerySet):
    """
    ONE central definition of what counts as 'spending' and 'income'.
    Failed/pending payments and confirmed duplicates are never counted.
    Always use these instead of writing your own filters.
    """

    def spending(self):
        return self.filter(
            txn_type="debit", status="success", is_duplicate_confirmed=False
        )

    def income(self):
        return self.filter(
            txn_type="credit", status="success", is_duplicate_confirmed=False
        )


class Transaction(models.Model):
    class TxnType(models.TextChoices):
        DEBIT = "debit", "Debit (money out)"
        CREDIT = "credit", "Credit (money in)"

    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        FAILED = "failed", "Failed"
        PENDING = "pending", "Pending"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="transactions"
    )
    batch = models.ForeignKey(
        ImportBatch,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transactions",
    )
    source = models.ForeignKey(TransactionSource, on_delete=models.PROTECT)

    txn_id = models.CharField(max_length=100, blank=True)
    timestamp = models.DateTimeField()
    description = models.CharField(max_length=255, blank=True)
    # Money is ALWAYS Decimal, never float. Amount is always positive;
    # txn_type says whether it is money in or out.
    amount = models.DecimalField(max_digits=12, decimal_places=2)
    txn_type = models.CharField(max_length=6, choices=TxnType.choices)
    merchant = models.CharField(max_length=150, blank=True)
    category = models.ForeignKey(
        Category,
        null=True,
        blank=True,
        on_delete=models.SET_NULL,
        related_name="transactions",
    )
    reference_number = models.CharField(max_length=100, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.SUCCESS
    )

    categorisation_reason = models.CharField(max_length=255, blank=True)
    is_duplicate_confirmed = models.BooleanField(default=False)
    is_demo = models.BooleanField(default=False)
    raw_row = models.JSONField(default=dict, blank=True)  # original CSV row, for audit
    created_at = models.DateTimeField(auto_now_add=True)

    objects = TransactionQuerySet.as_manager()

    class Meta:
        ordering = ["-timestamp"]
        indexes = [
            models.Index(fields=["user", "-timestamp"]),
            models.Index(fields=["user", "reference_number"]),
        ]
        constraints = [
            models.CheckConstraint(
                condition=Q(amount__gt=0), name="transaction_amount_positive"
            )
        ]

    def __str__(self):
        sign = "-" if self.txn_type == self.TxnType.DEBIT else "+"
        return f"{self.timestamp:%Y-%m-%d} {sign}₹{self.amount} {self.merchant or self.description}"


class DuplicateReview(models.Model):
    """
    A SUSPECTED duplicate that the user must review.
    'transaction' is the record suspected of being the extra copy of
    'possible_duplicate_of'. Nothing is deleted automatically.
    """

    class Status(models.TextChoices):
        PENDING = "pending", "Pending review"
        CONFIRMED = "confirmed", "Confirmed duplicate"
        REJECTED = "rejected", "Not a duplicate"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL,
        on_delete=models.CASCADE,
        related_name="duplicate_reviews",
    )
    transaction = models.ForeignKey(
        Transaction, on_delete=models.CASCADE, related_name="duplicate_flags"
    )
    possible_duplicate_of = models.ForeignKey(
        Transaction, on_delete=models.CASCADE, related_name="flagged_as_original"
    )
    confidence = models.PositiveSmallIntegerField(
        validators=[MinValueValidator(0), MaxValueValidator(100)],
        help_text="0-100. Higher means more likely to be a real duplicate.",
    )
    reasons = models.JSONField(default=list, blank=True)  # e.g. ["Same reference number"]
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.PENDING
    )
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(null=True, blank=True)

    class Meta:
        ordering = ["-created_at"]
        constraints = [
            models.UniqueConstraint(
                fields=["transaction", "possible_duplicate_of"],
                name="unique_duplicate_pair",
            ),
            models.CheckConstraint(
                condition=~Q(transaction=F("possible_duplicate_of")),
                name="duplicate_pair_must_differ",
            ),
        ]

    def __str__(self):
        return f"Review #{self.pk} ({self.confidence}%) - {self.status}"