from typing import Annotated

from fastapi import APIRouter, Depends, Response, status
from sqlalchemy.orm import Session

from app import services
from app.config import Settings, get_settings
from app.database import get_db
from app.dependencies import get_model
from app.schemas import ScoreRequest, ScoreResponse
from app.scoring import FraudModel
from app.security import get_caller_role

router = APIRouter(prefix="/api/v1", tags=["scoring"], dependencies=[Depends(get_caller_role)])


@router.post(
    "/score",
    response_model=ScoreResponse,
    status_code=status.HTTP_201_CREATED,
    responses={200: {"model": ScoreResponse, "description": "Already scored, stored result"}},
)
def score(
    request: ScoreRequest,
    response: Response,
    db: Annotated[Session, Depends(get_db)],
    model: Annotated[FraudModel, Depends(get_model)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    record, created = services.score_transaction(db, model, settings, request)
    if not created:
        response.status_code = status.HTTP_200_OK
    return record
