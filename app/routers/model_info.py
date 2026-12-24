from typing import Annotated

from fastapi import APIRouter, Depends

from app.config import Settings, get_settings
from app.dependencies import get_model
from app.features import FEATURE_NAMES
from app.schemas import ModelInfo
from app.scoring import FraudModel
from app.security import get_caller_role

router = APIRouter(prefix="/api/v1", tags=["model"], dependencies=[Depends(get_caller_role)])


@router.get("/model", response_model=ModelInfo)
def model_info(
    model: Annotated[FraudModel, Depends(get_model)],
    settings: Annotated[Settings, Depends(get_settings)],
):
    return {
        "version": model.version,
        "algorithm": model.algorithm,
        "trained_at": model.trained_at,
        "features": FEATURE_NAMES,
        "thresholds": {
            "review": settings.review_threshold,
            "decline": settings.decline_threshold,
        },
        "metrics": model.metrics,
    }
