
import json
import base64
from email.message import EmailMessage
from google.oauth2.credentials import Credentials
from google.auth.transport.requests import Request
from googleapiclient.discovery import build

from sqlalchemy.orm import Session

from app.models import GmailAccount
from app.config import GOOGLE_CLIENT_ID, GOOGLE_CLIENT_SECRET
from app.services.encryption_service import decrypt_token


def get_gmail_service(
    db: Session,
    user_id: int,
    gmail_account_id: int
):
    # 1. Find the Gmail account belonging to this application user
    gmail_account = (
        db.query(GmailAccount)
        .filter(
            GmailAccount.id == gmail_account_id,
            GmailAccount.user_id == user_id
        )
        .first()
    )

    if not gmail_account:
        raise ValueError("Connected Gmail account not found.")

    # 2. Decrypt the stored refresh token
    refresh_token = decrypt_token(
        gmail_account.encrypted_refresh_token
    )

    # 3. Load the granted OAuth scopes
    scopes = json.loads(gmail_account.scopes)

    # 4. Create Google credentials
    credentials = Credentials(
        token=None,
        refresh_token=refresh_token,
        token_uri="https://oauth2.googleapis.com/token",
        client_id=GOOGLE_CLIENT_ID,
        client_secret=GOOGLE_CLIENT_SECRET,
        scopes=scopes
    )

    # 5. Generate a fresh access token
    credentials.refresh(Request())

    # 6. Initialize Gmail API client
    gmail_service = build(
        "gmail",
        "v1",
        credentials=credentials,
        cache_discovery=False
    )

    return gmail_service




def get_gmail_profile(
    db: Session,
    user_id: int,
    gmail_account_id: int
):
    gmail_service = get_gmail_service(
        db=db,
        user_id=user_id,
        gmail_account_id=gmail_account_id
    )

    profile = (
        gmail_service.users()
        .getProfile(userId="me")
        .execute()
    )

    return {
        "email_address": profile["emailAddress"],
        "messages_total": profile["messagesTotal"],
        "threads_total": profile["threadsTotal"]
    }




def send_email(
    db: Session,
    user_id: int,
    gmail_account_id: int,
    recipient: str,
    subject: str,
    body: str
):
    # 1. Validate required fields
    if not recipient or not subject or not body:
        raise ValueError("Recipient, subject, and body are required.")

    # 2. Initialize Gmail API
    gmail_service = get_gmail_service(
        db=db,
        user_id=user_id,
        gmail_account_id=gmail_account_id
    )

    # 3. Create email message
    message = EmailMessage()

    message["To"] = recipient
    message["Subject"] = subject
    message.set_content(body)

    # 4. Encode email message
    encoded_message = base64.urlsafe_b64encode(
        message.as_bytes()
    ).decode()

    # 5. Send email through Gmail API
    result = (
        gmail_service.users()
        .messages()
        .send(
            userId="me",
            body={"raw": encoded_message}
        )
        .execute()
    )

    return {
        "message_id": result["id"],
        "thread_id": result.get("threadId"),
        "status": "sent"
    }
