"""Purpose-isolated customer authorization; no native/admin credential reuse."""
from datetime import datetime
from sqlalchemy import DateTime, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from app.db.base import Base


class CustomerAccountSession(Base):
    __tablename__ = "customer_account_sessions"
    token_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_id: Mapped[str] = mapped_column(ForeignKey("shared_principals.id", ondelete="RESTRICT"), index=True)
    epoch: Mapped[int] = mapped_column(Integer)
    method: Mapped[str] = mapped_column(String(32))
    auth_time: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerAuthorizationCode(Base):
    __tablename__ = "customer_authorization_codes"
    code_hash: Mapped[str] = mapped_column(String(64), primary_key=True)
    principal_id: Mapped[str] = mapped_column(ForeignKey("shared_principals.id", ondelete="RESTRICT"))
    session_hash: Mapped[str] = mapped_column(ForeignKey("customer_account_sessions.token_hash", ondelete="RESTRICT"))
    client_id: Mapped[str] = mapped_column(String(128))
    redirect_uri: Mapped[str] = mapped_column(String(2048))
    challenge: Mapped[str] = mapped_column(String(43))
    state: Mapped[str] = mapped_column(String(256))
    nonce: Mapped[str] = mapped_column(String(256))
    epoch: Mapped[int] = mapped_column(Integer)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)


class CustomerLoginAttempt(Base):
    __tablename__ = "customer_login_attempts"
    id: Mapped[str] = mapped_column(String(64), primary_key=True)
    browser_hash: Mapped[str] = mapped_column(String(64))
    provider: Mapped[str] = mapped_column(String(16))
    authorization_json: Mapped[str] = mapped_column(Text)
    expected_principal_id: Mapped[str | None] = mapped_column(String(36), nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    # Telegram approval is insufficient: only the original browser can return
    # this bot-delivered proof. Native provider callbacks never read it.
    telegram_id: Mapped[str | None] = mapped_column(String(32), nullable=True)
    return_hash: Mapped[str | None] = mapped_column(String(64), nullable=True)
