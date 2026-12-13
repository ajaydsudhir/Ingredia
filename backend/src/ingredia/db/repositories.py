from sqlalchemy import select
from sqlalchemy.orm import Session

from ingredia.db.models import ChefSession, Ingredient
from ingredia.schemas import DetectedIngredients


class SessionRepository:
    """Data access for chef sessions. Owns queries so routes stay free of SQL."""

    def __init__(self, db: Session) -> None:
        self._db = db

    def create(self) -> ChefSession:
        chef_session = ChefSession()
        self._db.add(chef_session)
        self._db.commit()
        self._db.refresh(chef_session)
        return chef_session

    def get(self, session_id: str) -> ChefSession | None:
        return self._db.scalar(select(ChefSession).where(ChefSession.id == session_id))

    def confirm(
        self,
        chef_session: ChefSession,
        ingredients: DetectedIngredients,
        dietary_notes: str | None,
        allergies: list[str],
    ) -> ChefSession:
        """Replace the session's ingredient list with the user's confirmed list."""
        chef_session.ingredients.clear()  # delete-orphan removes the old rows
        chef_session.ingredients.extend(
            Ingredient(
                name=item.name,
                quantity=item.quantity,
                confidence=None,
                source=item.source,
            )
            for item in ingredients.items
        )
        chef_session.dietary_notes = dietary_notes
        chef_session.allergies = allergies
        self._db.commit()
        self._db.refresh(chef_session)
        return chef_session
