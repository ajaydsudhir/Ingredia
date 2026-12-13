from collections.abc import Callable, Iterator
from typing import Annotated

from fastapi import Depends, HTTPException, Request, status
from sqlalchemy.orm import Session

from ingredia.db.repositories import SessionRepository
from ingredia.ratelimit import FixedWindowLimiter


def get_db(request: Request) -> Iterator[Session]:
    with request.app.state.session_factory() as db:
        yield db


def get_session_repository(db: Annotated[Session, Depends(get_db)]) -> SessionRepository:
    return SessionRepository(db)


SessionRepo = Annotated[SessionRepository, Depends(get_session_repository)]


def rate_limit(bucket: str) -> Callable[[Request], None]:
    """Reject the request with 429 when the client exceeds the bucket's limit."""

    def check(request: Request) -> None:
        limiter: FixedWindowLimiter = request.app.state.limiters[bucket]
        client = request.client.host if request.client else "unknown"
        if not limiter.allow(client):
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Wait a minute and try again.",
            )

    return check
