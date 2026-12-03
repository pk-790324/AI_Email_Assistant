
import uuid
import logging

from fastapi import APIRouter, Depends, HTTPException, Request
from sqlalchemy.orm import Session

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
    http_request: Request,
    db: Session = Depends(get_db)
):

    conversation_id = request.conversation_id or str(uuid.uuid4())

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

        saved_draft = draft_service.create_draft(
            db,
            draft_data
        )

        return EmailGenerationResponse(
            status="draft_created",
            message="Email generated and saved successfully.",
            conversation_id=conversation_id,
            draft=saved_draft,
            missing_information=[]
        )

    except Exception:

        logging.exception("Email generation failed")

        raise HTTPException(
            status_code=502,
            detail="Email generation failed."
        )





@router.post("/draft/{draft_id}/approve")
def approve_email_draft(
    draft_id: int,
    db: Session = Depends(get_db)
):

    try:
        draft = draft_service.approve_draft(db, draft_id)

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
    db: Session = Depends(get_db)
):

    try:
        draft = draft_service.reject_draft(db, draft_id)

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
