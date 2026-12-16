from sqlalchemy import Column, Integer, String, Boolean, DateTime
from sqlalchemy.sql import func

from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(
        String(150),
        nullable=False
    )

    username = Column(
        String(100),
        unique=True,
        index=True,
        nullable=False
    )

    email = Column(
        String(150),
        unique=True,
        index=True,
        nullable=True
    )

    # Parent email delivery is deliberately disabled until the address has
    # been verified and the school's lawful-basis / preference workflow has
    # enabled notifications for this account.
    email_verified_at = Column(
        DateTime(timezone=True),
        nullable=True,
    )

    email_notifications_enabled = Column(
        Boolean,
        nullable=False,
        default=False,
        server_default="0",
    )

    password_hash = Column(
        String(255),
        nullable=False
    )

    # Incremented whenever credentials are reset so previously issued JWTs
    # can be rejected without keeping server-side session records.
    auth_version = Column(Integer, nullable=False, default=0, server_default="0")

    role = Column(
        String(30),
        nullable=False
    )

    is_active = Column(
        Boolean,
        default=True
    )

    created_at = Column(
        DateTime(timezone=True),
        server_default=func.now()
    )
