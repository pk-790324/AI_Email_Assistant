
from datetime import datetime, timezone

from sqlalchemy import (
    Column,
    Integer,
    String,
    Text,
    DateTime,
    ForeignKey,
    UniqueConstraint,
    func
)

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    full_name = Column(String(150), nullable=False)

    email = Column(String(255), unique=True, index=True, nullable=False)

    password_hash = Column(String(255), nullable=False)

    created_at = Column(DateTime, default=datetime.utcnow)


class EmailDraft(Base):
    __tablename__ = "email_drafts"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    recipient = Column(String(255), nullable=False)
    subject = Column(String(255), nullable=False)
    body = Column(Text, nullable=False)
    tone = Column(String(50), default="professional")
    status = Column(String(50), default="draft")
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )


class EmailHistory(Base):
    __tablename__ = "email_history"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True)
    conversation_id = Column(String(100), nullable=False, index=True)
    role = Column(String(20), nullable=False)
    content = Column(Text, nullable=False)
    created_at = Column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc)
    )





class GmailAccount(Base):
    __tablename__ = "gmail_accounts"

    __table_args__ = (
        UniqueConstraint(
            "user_id",
            "email_address",
            name="uq_user_gmail_account"
        ),
    )

    id = Column(
        Integer,
        primary_key=True,
        index=True
    )

    # Which application user owns this Gmail account?
    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    # Connected Google email address
    email_address = Column(
        String(255),
        nullable=False
    )

    # Encrypted refresh token
    encrypted_refresh_token = Column(
        Text,
        nullable=False
    )

    # Granted OAuth scopes
    scopes = Column(
        Text,
        nullable=False
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )

    updated_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now()
    )



class SentEmail(Base):
    __tablename__ = "sent_emails"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer,
        ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False,
        index=True
    )

    gmail_account_id = Column(
        Integer,
        ForeignKey("gmail_accounts.id", ondelete="CASCADE"),
        nullable=False
    )

    draft_id = Column(
        Integer,
        ForeignKey("email_drafts.id"),
        nullable=False
    )

    recipient = Column(String(255), nullable=False)
    subject = Column(String(500), nullable=False)
    body = Column(Text, nullable=False)

    gmail_message_id = Column(String(255), nullable=False)
    gmail_thread_id = Column(String(255), nullable=True)

    status = Column(
        String(30),
        nullable=False,
        default="sent"
    )

    sent_at = Column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False
    )
