from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse

from .models import UserProfile

User = get_user_model()
GOOD_PASSWORD = "Str0ng!Passw0rd#9"


class SignupTests(TestCase):
    def test_signup_page_loads(self):
        self.assertEqual(self.client.get(reverse("signup")).status_code, 200)

    def test_signup_creates_user_profile_and_logs_in(self):
        response = self.client.post(
            reverse("signup"),
            {"username": "aarthi", "password1": GOOD_PASSWORD, "password2": GOOD_PASSWORD},
        )
        self.assertRedirects(response, reverse("overview"))
        user = User.objects.get(username="aarthi")
        self.assertTrue(UserProfile.objects.filter(user=user).exists())
        # Logged in straight away: the protected overview page opens.
        self.assertEqual(self.client.get(reverse("overview")).status_code, 200)

    def test_signup_rejects_weak_password_and_duplicate_username(self):
        User.objects.create_user("aarthi", password=GOOD_PASSWORD)
        response = self.client.post(
            reverse("signup"),
            {"username": "aarthi", "password1": "abc", "password2": "abc"},
        )
        self.assertEqual(response.status_code, 200)
        self.assertIn("username", response.context["form"].errors)
        self.assertIn("password2", response.context["form"].errors)
        self.assertEqual(User.objects.count(), 1)


class LoginLogoutTests(TestCase):
    def setUp(self):
        self.user = User.objects.create_user("aarthi", password=GOOD_PASSWORD)

    def test_login_with_wrong_password_fails(self):
        response = self.client.post(
            reverse("login"), {"username": "aarthi", "password": "wrong"}
        )
        self.assertEqual(response.status_code, 200)
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_then_logout(self):
        response = self.client.post(
            reverse("login"), {"username": "aarthi", "password": GOOD_PASSWORD}
        )
        self.assertRedirects(response, reverse("overview"))
        response = self.client.post(reverse("logout"))
        self.assertRedirects(response, reverse("login"))
        self.assertNotIn("_auth_user_id", self.client.session)

    def test_logout_requires_post(self):
        self.client.force_login(self.user)
        self.assertEqual(self.client.get(reverse("logout")).status_code, 405)

    def test_protected_pages_redirect_anonymous_users_to_login(self):
        for name in ("overview", "transactions", "budget_planner", "settings_page"):
            response = self.client.get(reverse(name))
            self.assertEqual(response.status_code, 302, name)
            self.assertTrue(response["Location"].startswith(reverse("login")), name)
