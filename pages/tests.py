from unittest.mock import MagicMock, patch

from django.contrib.auth.hashers import make_password
from django.test import TestCase
from django.urls import reverse


class CustomAccountLoginTests(TestCase):
    def make_cursor_context(self, row):
        cursor = MagicMock()
        cursor.fetchone.return_value = row
        context = MagicMock()
        context.__enter__.return_value = cursor
        context.__exit__.return_value = False
        return cursor, context

    def test_valid_custom_account_login_reaches_home(self):
        password = "Strong-test-password-741!"
        login_cursor, login_context = self.make_cursor_context(
            (42, make_password(password), True)
        )
        home_cursor, home_context = self.make_cursor_context(("tester", True))

        with patch(
            "authentication.views.connection.cursor",
            return_value=login_context,
        ):
            response = self.client.post(
                reverse("login"),
                {"username": "tester", "password": password},
            )

        self.assertRedirects(response, reverse("home"))
        self.assertEqual(self.client.session["account_id"], 42)

        with patch("pages.views.connection.cursor", return_value=home_context):
            response = self.client.get(reverse("home"))

        self.assertEqual(response.status_code, 200)
        self.assertContains(response, "Welcome, tester!")
        login_cursor.execute.assert_called_once()
        home_cursor.execute.assert_called_once()

    def test_home_redirects_to_login_without_custom_account_session(self):
        response = self.client.get(reverse("home"))

        self.assertRedirects(response, reverse("login"))
