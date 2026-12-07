from django.contrib import admin

from .models import AgentExecutionLog, FinancialInsight


@admin.register(AgentExecutionLog)
class AgentExecutionLogAdmin(admin.ModelAdmin):
    list_display = ("created_at", "user", "agent_name", "phase", "status", "duration_ms")
    list_filter = ("agent_name", "phase", "status")


@admin.register(FinancialInsight)
class FinancialInsightAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "insight_type", "severity", "is_dismissed", "created_at")
    list_filter = ("insight_type", "severity", "is_dismissed")