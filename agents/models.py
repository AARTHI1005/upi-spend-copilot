from django.conf import settings
from django.db import models


class AgentExecutionLog(models.Model):
    """
    One row per step the orchestrator actually performs.
    Rows with the same run_id belong to one user request.
    Stores short summaries and results only, never internal reasoning.
    """

    class Phase(models.TextChoices):
        OBSERVE = "observe", "Observe"
        ANALYSE = "analyse", "Analyse"
        PLAN = "plan", "Plan"
        EXECUTE = "execute", "Execute"
        VERIFY = "verify", "Verify"
        UPDATE = "update", "Update"

    class Status(models.TextChoices):
        SUCCESS = "success", "Success"
        WARNING = "warning", "Warning"
        FAILED = "failed", "Failed"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="agent_logs"
    )
    run_id = models.UUIDField(db_index=True)
    request_text = models.CharField(max_length=500, blank=True)
    step_order = models.PositiveSmallIntegerField(default=0)
    phase = models.CharField(max_length=10, choices=Phase.choices)
    agent_name = models.CharField(max_length=50)  # e.g. "Orchestrator", "Budget Agent"
    summary = models.TextField()
    details = models.JSONField(default=dict, blank=True)
    status = models.CharField(
        max_length=10, choices=Status.choices, default=Status.SUCCESS
    )
    duration_ms = models.PositiveIntegerField(default=0)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at", "step_order"]

    def __str__(self):
        return f"{self.agent_name} / {self.phase} / {self.status}"


class FinancialInsight(models.Model):
    """A finding produced by an agent, for example by the Financial Detective."""

    class InsightType(models.TextChoices):
        LARGE_TRANSACTION = "large_transaction", "Large transaction"
        CATEGORY_SPIKE = "category_spike", "Category spike"
        RECURRING = "recurring", "Recurring payment"
        REPEATED_PAYMENT = "repeated_payment", "Repeated payment"
        DUPLICATE = "duplicate", "Possible duplicate"
        HABIT_CHANGE = "habit_change", "Change in habits"
        BUDGET = "budget", "Budget alert"
        OTHER = "other", "Other"

    class Severity(models.TextChoices):
        INFO = "info", "Info"
        WARNING = "warning", "Warning"
        ALERT = "alert", "Alert"

    user = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="insights"
    )
    insight_type = models.CharField(max_length=20, choices=InsightType.choices)
    severity = models.CharField(
        max_length=10, choices=Severity.choices, default=Severity.INFO
    )
    title = models.CharField(max_length=200)
    explanation = models.TextField()
    transactions = models.ManyToManyField(
        "transactions.Transaction", blank=True, related_name="insights"
    )  # the supporting evidence
    is_dismissed = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ["-created_at"]

    def __str__(self):
        return f"[{self.severity}] {self.title}"