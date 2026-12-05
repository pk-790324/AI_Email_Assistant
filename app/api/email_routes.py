
import uuid
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session
from app.models import EmailDraft, User,SentEmail
from app.database import get_db
from app.api.auth_routes import get_current_user
from app.services.gmail_service import send_email

from app.schemas.email_schema import (
    EmailDraftCreate,
    EmailDraftResponse,
    EmailInstruction,
    GeneratedEmail,
    EmailGenerationResponse,
)
from app.services import draft_service
from app.services.ai_email_service import generate_email
import logging

logger = logging.getLogger(__name__)
router = APIRouter(
    prefix="/api/email",
    tags=["Email Assistant"]
)


@router.get("/drafts", response_model=list[EmailDraftResponse])
def get_email_drafts(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    return draft_service.get_all_drafts(db, current_user.id)


@router.get("/draft/{draft_id}", response_model=EmailDraftResponse)
def get_email_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    draft = draft_service.get_draft_by_id(
        db,
        draft_id,
        current_user.id
    )

    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    return draft


@router.put("/draft/{draft_id}", response_model=EmailDraftResponse)
def update_email_draft(
    draft_id: int,
    draft_data: EmailDraftCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        draft = draft_service.update_draft(
            db,
            draft_id,
            draft_data,
            current_user.id
        )
    except ValueError as error:
        raise HTTPException(status_code=409, detail=str(error))

    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    return draft


@router.delete("/draft/{draft_id}")
def delete_email_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    deleted = draft_service.delete_draft(
        db,
        draft_id,
        current_user.id
    )

    if not deleted:
        raise HTTPException(status_code=404, detail="Draft not found")

    return {"message": "Draft deleted successfully"}




@router.post(
    "/generate",
    response_model=EmailGenerationResponse
)
def generate_email_draft(
    request: EmailInstruction,
    http_request: Request,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    conversation_id = request.conversation_id or str(uuid.uuid4())

    if request.draft_id is not None:
        existing_draft = draft_service.get_draft_by_id(
            db,
            request.draft_id,
            current_user.id
        )
        if existing_draft is None:
            raise HTTPException(status_code=404, detail="Draft not found")
        if existing_draft.status != "draft":
            raise HTTPException(
                status_code=409,
                detail="Only drafts awaiting review can be edited"
            )

    config = {
        "configurable": {
            "thread_id": conversation_id
        }
    }

    try:

        graph = http_request.app.state.email_graph

        if request.conversation_id:
            initial_state = {
                "instruction": request.instruction,
                "conversation_history": [request.instruction]
            }
        else:
            initial_state = {
                "instruction": request.instruction,
                "conversation_history": [request.instruction],
                "generated_email": {},
                "missing_information": [],
                "status": ""
            }

        result = graph.invoke(
            initial_state,
            config=config
        )

        if result["status"] == "needs_clarification":

            return EmailGenerationResponse(
                status="needs_clarification",
                message="Please provide the missing information.",
                conversation_id=conversation_id,
                missing_information=result["missing_information"]
            )

        generated = result["generated_email"]

        draft_data = EmailDraftCreate(
            recipient=generated["recipient"],
            subject=generated["subject"],
            body=generated["body"],
            tone=generated.get("tone", "professional")
        )

        if request.draft_id is None:
            saved_draft = draft_service.create_draft(
                db,
                draft_data,
                current_user.id
            )
            status = "draft_created"
            message = "Email generated and saved successfully."
        else:
            try:
                saved_draft = draft_service.update_draft(
                    db,
                    request.draft_id,
                    draft_data,
                    current_user.id
                )
            except ValueError as error:
                raise HTTPException(status_code=409, detail=str(error)) from error
            if saved_draft is None:
                raise HTTPException(status_code=404, detail="Draft not found")
            status = "draft_updated"
            message = "Email draft updated successfully."

        return EmailGenerationResponse(
            status=status,
            message=message,
            conversation_id=conversation_id,
            draft=saved_draft,
            missing_information=[]
        )

    except HTTPException:
        raise

    except Exception:

        logging.exception("Email generation failed")

        raise HTTPException(
            status_code=502,
            detail="Email generation failed."
        )





@router.post("/draft/{draft_id}/approve")
def approve_email_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        draft = draft_service.approve_draft(
            db,
            draft_id,
            current_user.id
        )

        if draft is None:
            raise HTTPException(
                status_code=404,
                detail="Draft not found"
            )

        return {
            "status": draft.status,
            "message": "Email draft approved successfully.",
            "draft_id": draft.id,
            "recipient": draft.recipient,
            "subject": draft.subject
        }

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )


@router.post("/draft/{draft_id}/reject")
def reject_email_draft(
    draft_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):

    try:
        draft = draft_service.reject_draft(
            db,
            draft_id,
            current_user.id
        )

        if draft is None:
            raise HTTPException(
                status_code=404,
                detail="Draft not found"
            )

        return {
            "status": draft.status,
            "message": "Email draft rejected successfully.",
            "draft_id": draft.id
        }

    except ValueError as error:
        raise HTTPException(
            status_code=409,
            detail=str(error)
        )



@router.post("/draft/{draft_id}/send/{gmail_account_id}")
def send_approved_draft(
    draft_id: int,
    gmail_account_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    try:
        # 1. Lock the draft row to prevent concurrent sends
        draft = (
            db.query(EmailDraft)
            .filter(
                EmailDraft.id == draft_id,
                EmailDraft.user_id == current_user.id
            )
            .with_for_update()
            .first()
        )

        if not draft:
            raise HTTPException(
                status_code=404,
                detail="Email draft not found."
            )

        # 2. Only approved drafts can be sent
        if draft.status != "approved":
            raise HTTPException(
                status_code=409,
                detail=f"Cannot send draft with status: {draft.status}"
            )

        # 3. Send the approved email through Gmail
        result = send_email(
            db=db,
            user_id=current_user.id,
            gmail_account_id=gmail_account_id,
            recipient=draft.recipient,
            subject=draft.subject,
            body=draft.body
        )

        # 4. Update draft status
        draft.status = "sent"

       # 5. Create email history record
        sent_email = SentEmail(
            user_id=current_user.id,
            gmail_account_id=gmail_account_id,
            draft_id=draft.id,
            recipient=draft.recipient,
            subject=draft.subject,
            body=draft.body,
            gmail_message_id=result["message_id"],
            gmail_thread_id=result.get("thread_id"),
            status="sent"
        )

        db.add(sent_email)

        # 6. Save draft and email history together
        db.commit()
        db.refresh(draft)

        return {
            "message": "Approved email sent successfully!",
            "draft_id": draft.id,
            "recipient": draft.recipient,
            "status": draft.status,
            "gmail_message_id": result["message_id"],
            "gmail_thread_id": result.get("thread_id")
        }

    except HTTPException:
        db.rollback()
        raise

    except Exception:
        db.rollback()
        logger.exception("Failed to send approved email")

        raise HTTPException(
            status_code=502,
            detail="Email sending failed. Check the Gmail connection and server logs."
        )


@router.get("/history")
def get_email_history(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    emails = (
        db.query(SentEmail)
        .filter(SentEmail.user_id == current_user.id)
        .order_by(SentEmail.sent_at.desc())
        .all()
    )

    return {
        "total": len(emails),
        "emails": [
            {
                "id": email.id,
                "draft_id": email.draft_id,
                "recipient": email.recipient,
                "subject": email.subject,
                "body": email.body,
                "gmail_message_id": email.gmail_message_id,
                "gmail_thread_id": email.gmail_thread_id,
                "status": email.status,
                "sent_at": email.sent_at
            }
            for email in emails
        ]
    }
