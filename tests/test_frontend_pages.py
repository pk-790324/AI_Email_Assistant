import unittest
from unittest.mock import patch

from frontend.app import (
    APIError,
    clear_service_view,
    login_user,
    logout_user,
    send_generation_message,
    start_new_conversation,
)


class FrontendPageTests(unittest.TestCase):
    @patch("frontend.app.api_request")
    def test_successful_login_opens_services_page(self, api_request):
        api_request.side_effect = [
            {"access_token": "session-token"},
            {"full_name": "Test User", "email": "test@example.com"},
        ]

        result = login_user("test@example.com", "password")

        self.assertEqual(result[0], "session-token")
        self.assertFalse(result[3]["visible"])
        self.assertTrue(result[4]["visible"])
        self.assertIn("Signed in as", result[5])

    @patch("frontend.app.api_request", side_effect=APIError("Invalid credentials"))
    def test_failed_login_keeps_services_page_hidden(self, _api_request):
        result = login_user("test@example.com", "wrong-password")

        self.assertEqual(result[0], "")
        self.assertTrue(result[3]["visible"])
        self.assertFalse(result[4]["visible"])
        self.assertEqual(result[5], "")

    def test_logout_returns_to_authentication_page(self):
        result = logout_user()

        self.assertEqual(result[0], "")
        self.assertTrue(result[3]["visible"])
        self.assertFalse(result[4]["visible"])
        self.assertEqual(result[5], "")

    @patch("frontend.app.api_request")
    def test_revision_uses_same_redis_conversation_and_prior_draft(self, api_request):
        first_draft = {
            "id": 10,
            "recipient": "recipient@example.com",
            "subject": "Original subject",
            "body": "Original body",
            "tone": "professional",
            "status": "draft",
        }
        revised_draft = {
            **first_draft,
            "subject": "Updated subject",
            "body": "Updated body",
        }
        api_request.side_effect = [
            {
                "status": "draft_created",
                "message": "Draft saved.",
                "conversation_id": "redis-thread",
                "draft": first_draft,
            },
            {
                "status": "draft_updated",
                "message": "Draft updated.",
                "conversation_id": "redis-thread",
                "draft": revised_draft,
            },
        ]

        history, _, conversation_id, current_draft, draft_id, _ = (
            send_generation_message(
                "Write a follow-up email",
                [],
                "",
                None,
                "session-token",
            )
        )
        revised_history, _, next_conversation_id, current_draft, draft_id, _ = (
            send_generation_message(
                "Make the subject shorter",
                history,
                conversation_id,
                current_draft,
                "session-token",
            )
        )

        follow_up = api_request.call_args_list[1].kwargs["payload"]
        self.assertEqual(next_conversation_id, "redis-thread")
        self.assertEqual(follow_up["conversation_id"], "redis-thread")
        self.assertEqual(follow_up["draft_id"], 10)
        self.assertIn("Original body", follow_up["instruction"])
        self.assertIn("Make the subject shorter", follow_up["instruction"])
        self.assertEqual(draft_id, "10")
        self.assertEqual(len(revised_history), 4)

    def test_new_conversation_and_logout_clear_chat_state(self):
        self.assertEqual(
            start_new_conversation(),
            ([], "", "", None, "", "New conversation started. Existing drafts are unchanged."),
        )
        cleared = clear_service_view()
        self.assertEqual(cleared[:6], ("", [], "", None, "", ""))
        self.assertEqual(cleared[24], [])
        self.assertEqual(cleared[25], "")


if __name__ == "__main__":
    unittest.main()
