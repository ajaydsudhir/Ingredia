from datetime import UTC, datetime
from uuid import uuid4

from sqlalchemy import JSON, DateTime, Float, ForeignKey, String, text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


def _utcnow() -> datetime:
    return datetime.now(UTC)


class Base(DeclarativeBase):
    pass


class ChefSession(Base):
    """One user's kitchen session: the ingredients they confirmed and their chat thread."""

    __tablename__ = "chef_sessions"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=lambda: str(uuid4()))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow)
    # Free text such as 'vegetarian, allergic to peanuts'. Passed to the agent as constraints.
    dietary_notes: Mapped[str | None] = mapped_column(String(500))
    # Hard constraints. Recipes mentioning any of these are removed in code, not by the model.
    allergies: Mapped[list[str]] = mapped_column(JSON, default=list, server_default=text("'[]'"))

    ingredients: Mapped[list[Ingredient]] = relationship(
        back_populates="session", cascade="all, delete-orphan"
    )


class Ingredient(Base):
    __tablename__ = "ingredients"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    session_id: Mapped[str] = mapped_column(
        ForeignKey("chef_sessions.id", ondelete="CASCADE"), index=True
    )
    name: Mapped[str] = mapped_column(String(100))
    quantity: Mapped[str | None] = mapped_column(String(50))
    confidence: Mapped[float | None] = mapped_column(Float)
    # Where the item came from: "text", "image", or "user_edit".
    source: Mapped[str] = mapped_column(String(20))

    session: Mapped[ChefSession] = relationship(back_populates="ingredients")
