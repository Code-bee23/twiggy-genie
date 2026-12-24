from __future__ import annotations

import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, DateTime, Float, JSON, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.core.database import Base


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(64), primary_key=True, default=lambda: f"U-{uuid.uuid4().hex[:12]}")
    name: Mapped[str] = mapped_column(String(120), nullable=False, default="Twiggy Guest")
    email: Mapped[str] = mapped_column(String(255), unique=True, index=True, nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Dietary & ordering profile
    diet: Mapped[str] = mapped_column(String(24), nullable=False, default="veg")  # veg | nonveg | jain | eggetarian
    allergens: Mapped[list] = mapped_column(JSON, nullable=False, default=list)
    city: Mapped[str] = mapped_column(String(64), nullable=False, default="Bengaluru")
    budget: Mapped[float | None] = mapped_column(Float, nullable=True, default=None)

    # Delivery address & coordinates
    delivery_address: Mapped[str] = mapped_column(Text, nullable=False, default="")
    lat: Mapped[float] = mapped_column(Float, nullable=False, default=12.9716)
    lng: Mapped[float] = mapped_column(Float, nullable=False, default=77.5946)

    # Preferences & eval marker
    preferences: Mapped[dict] = mapped_column(JSON, nullable=False, default=dict)
    is_eval_user: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False)

    cart = relationship("Cart", back_populates="user", uselist=False, cascade="all, delete-orphan")
    orders = relationship("Order", back_populates="user", cascade="all, delete-orphan")
    conversations = relationship("Conversation", back_populates="user", cascade="all, delete-orphan")
