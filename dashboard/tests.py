from datetime import timedelta
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.contrib.staticfiles import finders
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from transactions.models import Category, Transaction, TransactionSource

User = get_user_model()


class StaticFilesTests(TestCase):
    def test_theme_css_is_found_by_staticfiles(self):
        # Regression: STATICFILES_DIRS used to be missing, so this returned None
        # and the whole stylesheet 404'd.
        self.assertIsNotNone(finders.find("css/theme.css"))


class PlaceholderPageTests(TestCase):
    def test_every_sidebar_page_opens_for_a_logged_in_user(self):
        user = User.objects.create_user("aarthi", password="Str0ng!Passw0rd#9")
        self.client.force_login(user)
        for name in (
            "overview", "transactions", "detective", "copilot", "budget_planner",
            "simulator", "agent_activity", "reminders", "settings_page",
        ):
            self.assertEqual(self.client.get(reverse(name)).status_code, 200, name)


class OverviewTotalsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data", verbosity=0)
        cls.user = User.objects.create_user("aarthi", password="Str0ng!Passw0rd#9")
        cls.other = User.objects.create_user("other", password="Str0ng!Passw0rd#9")
        cls.source = TransactionSource.objects.get(code="gpay")
        cls.category = Category.objects.get(name="Food")

    def add(self, amount, when, txn_type="debit", status="success", duplicate=False, user=None):
        return Transaction.objects.create(
            user=user or self.user,
            source=self.source,
            category=self.category,
            timestamp=when,
            amount=Decimal(amount),
            txn_type=txn_type,
            status=status,
            is_duplicate_confirmed=duplicate,
            merchant="Test",
        )

    def month_edges(self):
        now = timezone.localtime()
        first = now.replace(day=1, hour=0, minute=0, second=0, microsecond=0)
        next_first = (first + timedelta(days=32)).replace(day=1)
        return first, next_first

    def test_only_this_months_valid_transactions_are_counted(self):
        first, next_first = self.month_edges()
        self.add("100.00", first)                                  # first minute of month: counts
        self.add("50.50", next_first - timedelta(minutes=1))       # last minute of month: counts
        self.add("999.00", first - timedelta(minutes=1))           # previous month: ignored
        self.add("777.00", next_first)                             # next month: ignored (bug fix)
        self.add("10.00", first, status="failed")                  # failed payment: ignored
        self.add("10.00", first, duplicate=True)                   # confirmed duplicate: ignored
        self.add("5.00", first, user=self.other)                   # someone else's data: ignored
        self.add("300.00", first, txn_type="credit")               # income
        self.add("40.00", next_first, txn_type="credit")           # next month income: ignored

        self.client.force_login(self.user)
        context = self.client.get(reverse("overview")).context
        self.assertEqual(context["total_spending"], Decimal("150.50"))
        self.assertEqual(context["total_income"], Decimal("300.00"))
        # The transaction counter is deliberately "all imported records" for THIS user.
        self.assertEqual(context["transaction_count"], 8)

    def test_empty_account_shows_zero(self):
        self.client.force_login(self.user)
        context = self.client.get(reverse("overview")).context
        self.assertEqual(context["total_spending"], Decimal("0"))
        self.assertEqual(context["total_income"], Decimal("0"))
        self.assertEqual(context["transaction_count"], 0)
