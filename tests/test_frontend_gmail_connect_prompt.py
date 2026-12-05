import unittest
from unittest.mock import patch

from frontend.app import send_draft


class FirstSendGmailConnectPromptTests(unittest.TestCase):
    def test_prompts_unconnected_user_to_authorize_gmail(self):
        authorization_url = (
            "https://accounts.google.com/o/oauth2/auth"
            "?client_id=client&scope=gmail.send"
        )

        with patch(
            "frontend.app.api_request",
            side_effect=[
                [],
                {"authorization_url": authorization_url},
            ],
        ) as api_request:
            status, confirmation, connect_link = send_draft(
                draft_id=12,
                account_id=None,
                confirmed=True,
                token="app-token",
            )

        self.assertIn("No Gmail account is connected", status)
        self.assertFalse(confirmation)
        self.assertIn('href="https://accounts.google.com/o/oauth2/auth', connect_link)
        self.assertIn("Continue with Google", connect_link)
        self.assertEqual(api_request.call_count, 2)
        self.assertEqual(
            api_request.call_args_list[1].args[0],
            "/api/gmail/connect",
        )

    def test_asks_user_to_select_existing_account_without_reconnecting(self):
        with patch(
            "frontend.app.api_request",
            return_value=[{"id": 5, "email_address": "user@example.com"}],
        ) as api_request:
            status, confirmation, connect_link = send_draft(
                draft_id=12,
                account_id=None,
                confirmed=True,
                token="app-token",
            )

        self.assertEqual(status, "Select a connected Gmail account first.")
        self.assertFalse(confirmation)
        self.assertEqual(connect_link, "")
        api_request.assert_called_once()


if __name__ == "__main__":
    unittest.main()
