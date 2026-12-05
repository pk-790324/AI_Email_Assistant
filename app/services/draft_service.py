from sqlalchemy.orm import Session
from app.models import EmailDraft
from app.schemas.email_schema import EmailDraftCreate


def create_draft(
    db: Session,
    draft_data: EmailDraftCreate,
    user_id: int
):

    new_draft = EmailDraft(
        user_id=user_id,
        recipient=draft_data.recipient,
        subject=draft_data.subject,
        body=draft_data.body,
        tone=draft_data.tone
    )

    db.add(new_draft)
    db.commit()
    db.refresh(new_draft)

    return new_draft


def get_all_drafts(db: Session, user_id: int):

    return (
        db.query(EmailDraft)
        .filter(EmailDraft.user_id == user_id)
        .order_by(EmailDraft.created_at.desc())
        .all()
    )


def get_draft_by_id(db: Session, draft_id: int, user_id: int):

    return (
        db.query(EmailDraft)
        .filter(
            EmailDraft.id == draft_id,
            EmailDraft.user_id == user_id
        )
        .first()
    )


def update_draft(
    db: Session,
    draft_id: int,
    draft_data: EmailDraftCreate,
    user_id: int
):

    draft = get_draft_by_id(db, draft_id, user_id)

    if draft is None:
        return None
    
    if draft.status != "draft":
        raise ValueError("Only drafts awaiting review can be edited")

    draft.recipient = draft_data.recipient
    draft.subject = draft_data.subject
    draft.body = draft_data.body
    draft.tone = draft_data.tone

    db.commit()
    db.refresh(draft)

    return draft


def delete_draft(db: Session, draft_id: int, user_id: int):

    draft = get_draft_by_id(db, draft_id, user_id)

    if draft is None:
        return False

    db.delete(draft)
    db.commit()

    return True





def approve_draft(db: Session, draft_id: int, user_id: int):

    draft = get_draft_by_id(db, draft_id, user_id)

    if draft is None:
        return None

    if draft.status != "draft":
        raise ValueError("Only drafts awaiting review can be approved")

    draft.status = "approved"

    db.commit()
    db.refresh(draft)

    return draft


def reject_draft(db: Session, draft_id: int, user_id: int):

    draft = get_draft_by_id(db, draft_id, user_id)

    if draft is None:
        return None

    if draft.status != "draft":
        raise ValueError("Only drafts awaiting review can be rejected")

    draft.status = "rejected"

    db.commit()
    db.refresh(draft)

    return draft
