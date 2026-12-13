from fastapi import APIRouter, HTTPException, status

from ingredia.api.deps import SessionRepo
from ingredia.schemas import SessionOut

router = APIRouter(prefix="/api/v1/sessions", tags=["sessions"])


@router.post("", status_code=status.HTTP_201_CREATED, response_model=SessionOut)
def create_session(repo: SessionRepo) -> SessionOut:
    return SessionOut.model_validate(repo.create(), from_attributes=True)


@router.get("/{session_id}", response_model=SessionOut)
def get_session(session_id: str, repo: SessionRepo) -> SessionOut:
    chef_session = repo.get(session_id)
    if chef_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return SessionOut.model_validate(chef_session, from_attributes=True)
