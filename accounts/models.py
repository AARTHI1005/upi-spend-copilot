from django.conf import settings
from django.db import models


class UserProfile(models.Model):
    """Extra information about a user. Created automatically at signup."""

    user = models.OneToOneField(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile"
    )
    monthly_income = models.DecimalField(
        max_digits=12, decimal_places=2, null=True, blank=True
    )
    demo_mode = models.BooleanField(
        default=False, help_text="If on, demo/sample data is shown and clearly labelled."
    )
    created_at = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        return f"Profile of {self.user.username}"


class FinancialMemory(models.Model):
    """
    Persistent user-specific context (the 'Financial Memory').
    Examples of keys:
      goal:monthly_saving              -> {"amount": 3000}
      budget_preference:Shopping       -> {"limit": 2000}
      observation:2026-11              -> {"text": "Food spending rose 20%"}
    """

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="memories"
    )
    key = models.CharField(max_length=100)
    value = models.JSONField(default=dict, blank=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name_plural = "financial memories"
        constraints = [
            models.UniqueConstraint(
                fields=["user", "key"], name="unique_memory_key_per_user"
            )
        ]

    def __str__(self):
        return f"{self.user.username}: {self.key}"