from django.conf import settings
from django.db import models
from django.db.models import Q


class Budget(models.Model):
    """
    A monthly spending limit.
    category = empty -> the overall budget for that month.
    category = set   -> the limit for that one category.
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="budgets"
    )
    month = models.DateField(help_text="Always the 1st day of the month, e.g. 2026-12-01")
    category = models.ForeignKey(
        "transactions.Category",
        null=True,
        blank=True,
        on_delete=models.CASCADE,
        related_name="budgets",
    )
    limit_amount = models.DecimalField(max_digits=12, decimal_places=2)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-month", "category__name"]
        constraints = [
            models.UniqueConstraint(
                fields=["user", "month", "category"],
                name="unique_budget_per_category_per_month",
            ),
            # SQLite treats empty (NULL) values as different from each other,
            # so we need this extra rule to stop two "overall" budgets per month.
            models.UniqueConstraint(
                fields=["user", "month"],
                condition=Q(category__isnull=True),
                name="unique_overall_budget_per_month",
            ),
            models.CheckConstraint(
                condition=Q(limit_amount__gt=0), name="budget_limit_positive"
            ),
        ]

    def __str__(self):
        label = self.category.name if self.category else "Overall"
        return f"{self.month:%b %Y} {label}: ₹{self.limit_amount}"