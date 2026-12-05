import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.api.auth_routes import get_current_user
from app.api.email_routes import router as email_router
from app.api.gmail_routes import router as gmail_router
from app.database import Base, get_db
from app.models import EmailDraft, GmailAccount, User


class GeneratedEmailGraph:
    def __init__(self):
        self.generated_email = {
            "recipient": "recipient@example.com",
            "subject": "Test message",
            "body": "Test body",
        }
        self.invocations = []

    def invoke(self, initial_state, config):
        self.invocations.append((initial_state, config))
        return {
            "status": "generated",
            "generated_email": self.generated_email,
        }


class EmailDraftOwnershipTests(unittest.TestCase):
    def setUp(self):
        engine = create_engine(
            "sqlite://",
            connect_args={"check_same_thread": False},
            poolclass=StaticPool,
        )
        self.addCleanup(engine.dispose)
        Base.metadata.create_all(engine)

        self.session_factory = sessionmaker(bind=engine)
        with self.session_factory() as session:
            self.user = User(
                full_name="Test User",
                email="test@example.com",
                password_hash="not-used",
            )
            self.other_user = User(
                full_name="Other User",
                email="other@example.com",
                password_hash="not-used",
            )
            session.add_all([self.user, self.other_user])
            session.commit()
            session.refresh(self.user)
            session.expunge(self.user)
            session.refresh(self.other_user)
            session.expunge(self.other_user)

        app = FastAPI()
        app.include_router(email_router)
        app.include_router(gmail_router, prefix="/api")
        self.email_graph = GeneratedEmailGraph()
        app.state.email_graph = self.email_graph
        app.dependency_overrides[get_current_user] = lambda: self.user

        def override_db():
            with self.session_factory() as session:
                yield session

        app.dependency_overrides[get_db] = override_db
        self.client = TestClient(app)
        self.addCleanup(self.client.close)

    def test_manual_draft_creation_endpoint_is_removed(self):
        response = self.client.post(
            "/api/email/draft",
            json={
                "recipient": "recipient@example.com",
                "subject": "Test message",
                "body": "Test body",
            },
        )

        self.assertEqual(response.status_code, 404)

    def test_generate_endpoint_assigns_authenticated_owner(self):
        response = self.client.post(
            "/api/email/generate",
            json={"instruction": "Write a test email"},
        )

        self.assertEqual(response.status_code, 200)
        with self.session_factory() as session:
            draft = session.get(EmailDraft, response.json()["draft"]["id"])
            self.assertEqual(draft.user_id, self.user.id)

    def test_generate_follow_up_updates_the_existing_draft(self):
        first_response = self.client.post(
            "/api/email/generate",
            json={"instruction": "Write a test email"},
        )
        self.assertEqual(first_response.status_code, 200)
        first_result = first_response.json()
        draft_id = first_result["draft"]["id"]
        conversation_id = first_result["conversation_id"]

        self.email_graph.generated_email = {
            "recipient": "recipient@example.com",
            "subject": "Revised subject",
            "body": "Revised body",
        }
        follow_up_response = self.client.post(
            "/api/email/generate",
            json={
                "instruction": "Shorten the subject",
                "conversation_id": conversation_id,
                "draft_id": draft_id,
            },
        )

        self.assertEqual(follow_up_response.status_code, 200)
        follow_up = follow_up_response.json()
        self.assertEqual(follow_up["status"], "draft_updated")
        self.assertEqual(follow_up["draft"]["id"], draft_id)
        self.assertEqual(follow_up["draft"]["subject"], "Revised subject")
        self.assertEqual(
            self.email_graph.invocations[0][1]["configurable"]["thread_id"],
            self.email_graph.invocations[1][1]["configurable"]["thread_id"],
        )
        with self.session_factory() as session:
            drafts = session.query(EmailDraft).filter(
                EmailDraft.user_id == self.user.id
            ).all()
            self.assertEqual(len(drafts), 1)
            self.assertEqual(drafts[0].body, "Revised body")

    def test_generate_cannot_update_another_users_draft(self):
        with self.session_factory() as session:
            draft = EmailDraft(
                user_id=self.other_user.id,
                recipient="other@example.com",
                subject="Private draft",
                body="Do not change",
            )
            session.add(draft)
            session.commit()
            draft_id = draft.id

        response = self.client.post(
            "/api/email/generate",
            json={
                "instruction": "Change the subject",
                "conversation_id": "another-users-thread",
                "draft_id": draft_id,
            },
        )

        self.assertEqual(response.status_code, 404)
        self.assertEqual(self.email_graph.invocations, [])
        with self.session_factory() as session:
            draft = session.get(EmailDraft, draft_id)
            self.assertEqual(draft.subject, "Private draft")

    def test_draft_list_and_detail_are_scoped_to_authenticated_user(self):
        with self.session_factory() as session:
            own_draft = EmailDraft(
                user_id=self.user.id,
                recipient="own@example.com",
                subject="Private draft",
                body="Own body",
            )
            other_draft = EmailDraft(
                user_id=self.other_user.id,
                recipient="other@example.com",
                subject="Another user's draft",
                body="Other body",
            )
            session.add_all([own_draft, other_draft])
            session.commit()
            own_draft_id = own_draft.id
            other_draft_id = other_draft.id

        response = self.client.get("/api/email/drafts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            [draft["id"] for draft in response.json()],
            [own_draft_id],
        )

        response = self.client.get(f"/api/email/draft/{other_draft_id}")
        self.assertEqual(response.status_code, 404)

    def test_gmail_account_list_is_scoped_to_authenticated_user(self):
        with self.session_factory() as session:
            session.add_all([
                GmailAccount(
                    user_id=self.user.id,
                    email_address="own@gmail.com",
                    encrypted_refresh_token="encrypted",
                    scopes="[]",
                ),
                GmailAccount(
                    user_id=self.other_user.id,
                    email_address="other@gmail.com",
                    encrypted_refresh_token="encrypted",
                    scopes="[]",
                ),
            ])
            session.commit()

        response = self.client.get("/api/gmail/accounts")
        self.assertEqual(response.status_code, 200)
        self.assertEqual(
            response.json(),
            [{"id": 1, "email_address": "own@gmail.com"}],
        )

    def test_send_endpoint_accepts_authenticated_owner(self):
        with self.session_factory() as session:
            draft = EmailDraft(
                user_id=self.user.id,
                recipient="recipient@example.com",
                subject="Approved message",
                body="Test body",
                status="approved",
            )
            session.add(draft)
            session.commit()
            draft_id = draft.id

        with patch(
            "app.api.email_routes.send_email",
            return_value={"message_id": "test-message"},
        ) as send_email:
            response = self.client.post(
                f"/api/email/draft/{draft_id}/send/1"
            )

        self.assertEqual(response.status_code, 200)
        send_email.assert_called_once()
        with self.session_factory() as session:
            draft = session.get(EmailDraft, draft_id)
            self.assertEqual(draft.status, "sent")


if __name__ == "__main__":
    unittest.main()
