from django.contrib import admin

from .models import FinancialMemory, UserProfile


@admin.register(UserProfile)
class UserProfileAdmin(admin.ModelAdmin):
    list_display = ("user", "monthly_income", "demo_mode", "created_at")


@admin.register(FinancialMemory)
class FinancialMemoryAdmin(admin.ModelAdmin):
    list_display = ("user", "key", "value", "updated_at")
    list_filter = ("user",)