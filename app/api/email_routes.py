
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session
import logging
from app.database import get_db
from app.schemas.email_schema import (
    EmailDraftCreate,
    EmailDraftResponse,
    EmailInstruction,
    GeneratedEmail,
    EmailGenerationResponse,
)
from app.services import draft_service

from app.services.ai_email_service import generate_email

router = APIRouter(
    prefix="/api/email",
    tags=["Email Assistant"]
)


@router.post("/draft", response_model=EmailDraftResponse)
def create_email_draft(
    draft_data: EmailDraftCreate,
    db: Session = Depends(get_db)
):
    return draft_service.create_draft(db, draft_data)


@router.get("/drafts", response_model=list[EmailDraftResponse])
def get_email_drafts(db: Session = Depends(get_db)):
    return draft_service.get_all_drafts(db)


@router.get("/draft/{draft_id}", response_model=EmailDraftResponse)
def get_email_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
    draft = draft_service.get_draft_by_id(db, draft_id)

    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    return draft


@router.put("/draft/{draft_id}", response_model=EmailDraftResponse)
def update_email_draft(
    draft_id: int,
    draft_data: EmailDraftCreate,
    db: Session = Depends(get_db)
):
    draft = draft_service.update_draft(db, draft_id, draft_data)

    if draft is None:
        raise HTTPException(status_code=404, detail="Draft not found")

    return draft


@router.delete("/draft/{draft_id}")
def delete_email_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):
    deleted = draft_service.delete_draft(db, draft_id)

    if not deleted:
        raise HTTPException(status_code=404, detail="Draft not found")

    return {"message": "Draft deleted successfully"}




@router.post(
    "/generate",
    response_model=EmailGenerationResponse
)
def generate_email_draft(
    request: EmailInstruction,
    db: Session = Depends(get_db)
):
    try:
        ai_result = generate_email(request.instruction)
        generated = GeneratedEmail.model_validate(ai_result)

    except Exception:
        logging.exception("AI email generation failed")
        raise HTTPException(
            status_code=502,
            detail="Unable to generate email. Check the AI service logs."
        )

    missing = list(generated.missing_information)

    if not generated.recipient:
        missing.append("Recipient email address")

    if not generated.subject:
        missing.append("Email subject")

    if not generated.body:
        missing.append("Email content")

    if missing:
        return EmailGenerationResponse(
            status="needs_clarification",
            message="Please provide the missing information.",
            missing_information=list(dict.fromkeys(missing))
        )

    draft_data = EmailDraftCreate(
        recipient=generated.recipient,
        subject=generated.subject,
        body=generated.body,
        tone=generated.tone
    )

    saved_draft = draft_service.create_draft(db, draft_data)

    return EmailGenerationResponse(
        status="draft_created",
        message="AI-generated email draft saved successfully.",
        draft=saved_draft,
        missing_information=[]
    )
