from django.contrib import admin

from .models import Reminder


@admin.register(Reminder)
class ReminderAdmin(admin.ModelAdmin):
    list_display = ("title", "user", "amount", "due_date", "recurrence", "is_completed")
    list_filter = ("is_completed", "recurrence")