
import json
import logging

from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Request
)

from fastapi.responses import RedirectResponse
from sqlalchemy.orm import Session

from app.database import get_db
from app.models import User, GmailAccount

from app.api.auth_routes import get_current_user

from app.services.google_oauth_service import (
    generate_authorization_url,
    consume_oauth_state,
    exchange_authorization_code,
    verify_google_identity
)

from app.services.encryption_service import encrypt_token
from app.services.gmail_service import get_gmail_service
from app.schemas.gmail_schema import GmailAccountResponse

logger = logging.getLogger(__name__)

router = APIRouter(
    prefix="/gmail",
    tags=["Gmail OAuth"]
)


@router.get(
    "/accounts",
    response_model=list[GmailAccountResponse]
)
def list_gmail_accounts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return (
        db.query(GmailAccount)
        .filter(GmailAccount.user_id == current_user.id)
        .order_by(GmailAccount.id)
        .all()
    )


# -------------------------
# CONNECT GMAIL
# -------------------------

@router.get("/connect")
def connect_gmail(
    current_user: User = Depends(get_current_user)
):

    try:
        authorization_url = generate_authorization_url(
            current_user.id
        )

        return {
    "authorization_url": authorization_url
}

    except Exception:
        logger.exception("Could not initiate Gmail connection")

        raise HTTPException(
            status_code=500,
            detail="Could not initiate Gmail connection"
        )


# -------------------------
# GOOGLE OAUTH CALLBACK
# -------------------------

@router.get("/callback")
def gmail_callback(
    code: str | None = None,
    state: str | None = None,
    error: str | None = None,
    db: Session = Depends(get_db)
):

    if not state:
        raise HTTPException(
            status_code=400,
            detail="OAuth state is missing"
        )

    oauth_state = consume_oauth_state(state)

    if not oauth_state:
        raise HTTPException(
            status_code=400,
            detail="Invalid or expired OAuth state"
        )

    user_id, code_verifier = oauth_state

    if error:
        raise HTTPException(
            status_code=400,
            detail="Google authorization was denied"
        )

    if not code:
        raise HTTPException(
            status_code=400,
            detail="Authorization code is missing"
        )

    try:

        # Find the application user who started OAuth.
        user = db.query(User).filter(
            User.id == int(user_id)
        ).first()

        if not user:
            raise HTTPException(
                status_code=404,
                detail="Application user not found"
            )

        # Exchange authorization code for Google credentials.
        credentials = exchange_authorization_code(
            code,
            code_verifier
        )

        # Verify the Google account identity.
        google_identity = verify_google_identity(
            credentials
        )

        email_address = google_identity["email"]

        # Find an existing connection for this user and email.
        gmail_account = db.query(GmailAccount).filter(
            GmailAccount.user_id == user.id,
            GmailAccount.email_address == email_address
        ).first()

        # Encrypt the refresh token before database storage.
        if credentials.refresh_token:

            encrypted_refresh_token = encrypt_token(
                credentials.refresh_token
            )

        elif gmail_account:

            # Preserve an existing refresh token if Google
            # doesn't issue a new one during reconnection.
            encrypted_refresh_token = (
                gmail_account.encrypted_refresh_token
            )

        else:

            raise HTTPException(
                status_code=400,
                detail="No refresh token received. Reconnect with Google consent."
            )

        granted_scopes = credentials.scopes or []

        if gmail_account:

            gmail_account.encrypted_refresh_token = (
                encrypted_refresh_token
            )

            gmail_account.scopes = json.dumps(
                granted_scopes
            )

        else:

            gmail_account = GmailAccount(
                user_id=user.id,
                email_address=email_address,
                encrypted_refresh_token=encrypted_refresh_token,
                scopes=json.dumps(granted_scopes)
            )

            db.add(gmail_account)

        db.commit()
        db.refresh(gmail_account)

        return {
            "message": "Gmail account connected successfully!",
            "gmail_account_id": gmail_account.id,
            "email_address": gmail_account.email_address
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:

        db.rollback()

        logger.exception(
            "Gmail OAuth callback failed"
        )

        raise HTTPException(
            status_code=400,
            detail="Could not connect Gmail account"
        )




@router.get("/test-connection/{gmail_account_id}")
def test_gmail_connection(
    gmail_account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        gmail_service = get_gmail_service(
            db=db,
            user_id=current_user.id,
            gmail_account_id=gmail_account_id
        )

        return {
            "message": "Gmail API client initialized successfully!",
            "connection_status": "connected",
            "gmail_account_id": gmail_account_id
        }

    except ValueError as e:
        raise HTTPException(status_code=404, detail=str(e))

    except Exception:
        logger.exception("Gmail connection test failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to initialize Gmail connection. Check OAuth credentials and permissions."
        )
