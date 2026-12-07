from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.management import call_command
from django.db import IntegrityError, transaction
from django.test import TestCase
from django.utils import timezone

from .management.commands.seed_data import CATEGORIES, RULES, SOURCES
from .models import (
    Category,
    CategoryRule,
    DuplicateReview,
    Transaction,
    TransactionSource,
)

User = get_user_model()


class SeedDataTests(TestCase):
    def test_seed_creates_expected_rows_and_is_safe_to_repeat(self):
        call_command("seed_data", verbosity=0)
        call_command("seed_data", verbosity=0)  # running twice must not duplicate anything
        self.assertEqual(Category.objects.count(), len(CATEGORIES))
        self.assertEqual(TransactionSource.objects.count(), len(SOURCES))
        self.assertEqual(CategoryRule.objects.count(), sum(len(v) for v in RULES.values()))


class CategoryRuleConstraintTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data", verbosity=0)
        cls.food = Category.objects.get(name="Food")
        cls.user = User.objects.create_user("aarthi", password="Str0ng!Passw0rd#9")

    def test_duplicate_global_rule_is_rejected(self):
        # Regression: NULL users made duplicate global keywords possible.
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                CategoryRule.objects.create(user=None, keyword="swiggy", category=self.food)

    def test_user_can_have_personal_rule_for_a_global_keyword(self):
        CategoryRule.objects.create(user=self.user, keyword="swiggy", category=self.food)
        with self.assertRaises(IntegrityError):  # but only one per user
            with transaction.atomic():
                CategoryRule.objects.create(user=self.user, keyword="swiggy", category=self.food)


class TransactionRuleTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        call_command("seed_data", verbosity=0)
        cls.user = User.objects.create_user("aarthi", password="Str0ng!Passw0rd#9")
        cls.source = TransactionSource.objects.get(code="gpay")

    def make(self, amount="10.00", **extra):
        return Transaction.objects.create(
            user=self.user, source=self.source, timestamp=timezone.now(),
            amount=Decimal(amount), txn_type="debit", **extra,
        )

    def test_amount_must_be_positive(self):
        for bad in ("0.00", "-5.00"):
            with self.assertRaises(IntegrityError):
                with transaction.atomic():
                    self.make(bad)

    def test_spending_excludes_failed_pending_and_confirmed_duplicates(self):
        self.make("10.00")
        self.make("20.00", status="failed")
        self.make("30.00", status="pending")
        self.make("40.00", is_duplicate_confirmed=True)
        self.assertEqual(Transaction.objects.spending().count(), 1)

    def test_a_transaction_cannot_be_flagged_as_its_own_duplicate(self):
        txn = self.make()
        with self.assertRaises(IntegrityError):
            with transaction.atomic():
                DuplicateReview.objects.create(
                    user=self.user, transaction=txn, possible_duplicate_of=txn, confidence=50
                )
