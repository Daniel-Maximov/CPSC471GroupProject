from unittest.mock import MagicMock, patch

from django.contrib.auth.hashers import check_password
from django.test import SimpleTestCase
from django.urls import reverse


class CreateAccountTests(SimpleTestCase):
    databases = "__all__"

    def setUp(self):
        self.cursor = MagicMock()
        self.cursor_context = MagicMock()
        self.cursor_context.__enter__.return_value = self.cursor
        self.cursor_context.__exit__.return_value = False

    def test_create_account_inserts_hashed_password_and_redirects(self):
        raw_password = "Strong-test-password-741!"
        self.cursor.lastrowid = 42

        with patch(
            "authentication.views.connection.cursor",
            return_value=self.cursor_context,
        ) as cursor:
            response = self.client.post(
                reverse("create_account"),
                {
                    "username": "newuser",
                    "first_name": "New",
                    "middle_name": "",
                    "last_name": "User",
                    "email": "newuser@example.com",
                    "password": raw_password,
                    "password_confirm": raw_password,
                },
            )

        self.assertRedirects(
            response,
            reverse("member_setup"),
            fetch_redirect_response=False,
        )
        self.assertEqual(self.client.session["AccountId"], 42)
        cursor.assert_called_once()
        query, parameters = self.cursor.execute.call_args.args
        self.assertIn("INSERT INTO ACCOUNT", query)
        self.assertEqual(
            parameters[:5],
            ["newuser", "New", None, "User", "newuser@example.com"],
        )
        self.assertTrue(check_password(raw_password, parameters[5]))

    def test_password_mismatch_does_not_insert_account(self):
        with patch("authentication.views.connection.cursor") as cursor:
            response = self.client.post(
                reverse("create_account"),
                {
                    "username": "newuser",
                    "first_name": "New",
                    "middle_name": "",
                    "last_name": "User",
                    "email": "newuser@example.com",
                    "password": "Strong-test-password-741!",
                    "password_confirm": "Different-password-852!",
                },
            )

        self.assertEqual(response.status_code, 200)
        self.assertIn("password_confirm", response.context["form"].errors)
        cursor.assert_not_called()

    def test_middle_name_is_optional(self):
        response = self.client.get(reverse("create_account"))

        self.assertContains(response, 'name="middle_name"')
        self.assertFalse(response.context["form"].fields["middle_name"].required)

    def test_login_page_has_only_username_and_password_fields(self):
        response = self.client.get(reverse("login"))

        self.assertContains(response, 'name="username"')
        self.assertContains(response, 'name="password"')
        self.assertNotContains(response, 'name="email"')
        self.assertContains(response, "Not registered yet?")
