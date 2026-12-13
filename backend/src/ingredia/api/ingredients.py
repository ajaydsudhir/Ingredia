import logging
from typing import Annotated

from fastapi import APIRouter, Depends, File, HTTPException, Request, UploadFile, status
from pydantic import BaseModel, Field

from ingredia.api.deps import SessionRepo, rate_limit
from ingredia.config import get_settings
from ingredia.db.repositories import SessionRepository
from ingredia.extraction import ExtractionError
from ingredia.schemas import (
    ConfirmedIngredients,
    ConfirmIngredientsRequest,
    DetectedIngredients,
    IngredientItem,
)
from ingredia.services import Services, build_services
from ingredia.vision.detector import detect_ingredients
from ingredia.vision.images import ImageRejectedError, prepare_image

router = APIRouter(prefix="/api/v1/sessions/{session_id}/ingredients", tags=["ingredients"])
logger = logging.getLogger(__name__)


class ParseRequest(BaseModel):
    text: str = Field(min_length=1, max_length=2000)


def get_services(request: Request) -> Services:
    if request.app.state.services is None:
        try:
            request.app.state.services = build_services(get_settings())
        except Exception as exc:
            # Usually a missing API key. Say so, without leaking the configuration details.
            logger.error("model services could not be built: %s", type(exc).__name__)
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Model services are not configured",
            ) from exc
    services: Services = request.app.state.services
    return services


def _require_session(repo: SessionRepository, session_id: str) -> None:
    if repo.get(session_id) is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")


@router.put("", response_model=ConfirmedIngredients)
def confirm_ingredients(
    session_id: str, body: ConfirmIngredientsRequest, repo: SessionRepo
) -> ConfirmedIngredients:
    chef_session = repo.get(session_id)
    if chef_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    confirmed = DetectedIngredients(
        items=[
            IngredientItem(name=i.name, quantity=i.quantity, source="user_edit") for i in body.items
        ]
    )
    saved = repo.confirm(chef_session, confirmed, body.dietary_notes, body.allergies)
    return ConfirmedIngredients(
        dietary_notes=saved.dietary_notes,
        allergies=list(saved.allergies),
        items=DetectedIngredients(
            items=[
                IngredientItem(name=row.name, quantity=row.quantity, source="user_edit")
                for row in saved.ingredients
            ]
        ),
    )


@router.get("", response_model=ConfirmedIngredients)
def get_confirmed_ingredients(session_id: str, repo: SessionRepo) -> ConfirmedIngredients:
    chef_session = repo.get(session_id)
    if chef_session is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Session not found")
    return ConfirmedIngredients(
        dietary_notes=chef_session.dietary_notes,
        allergies=list(chef_session.allergies),
        items=DetectedIngredients(
            items=[
                IngredientItem(name=row.name, quantity=row.quantity, source="user_edit")
                for row in chef_session.ingredients
            ]
        ),
    )


@router.post(
    "/parse", response_model=DetectedIngredients, dependencies=[Depends(rate_limit("parse"))]
)
def parse_text(
    session_id: str,
    body: ParseRequest,
    repo: SessionRepo,
    services: Annotated[Services, Depends(get_services)],
) -> DetectedIngredients:
    _require_session(repo, session_id)
    try:
        return services.text_parser.extract(body.text)
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc


@router.post(
    "/detect", response_model=DetectedIngredients, dependencies=[Depends(rate_limit("detect"))]
)
def detect_from_image(
    session_id: str,
    repo: SessionRepo,
    services: Annotated[Services, Depends(get_services)],
    file: Annotated[UploadFile, File()],
) -> DetectedIngredients:
    _require_session(repo, session_id)
    # Read one byte past the limit so oversize uploads are detected without loading them whole.
    data = file.file.read(services.max_upload_bytes + 1)
    try:
        image = prepare_image(data, max_bytes=services.max_upload_bytes)
    except ImageRejectedError as exc:
        raise HTTPException(status_code=exc.status_code, detail=exc.message) from exc
    try:
        return detect_ingredients(services.detector, image)
    except ExtractionError as exc:
        raise HTTPException(status_code=status.HTTP_502_BAD_GATEWAY, detail=str(exc)) from exc
