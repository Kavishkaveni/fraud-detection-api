import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime
from sqlalchemy.orm import Session

from app import services
from app.database import get_db
from app.schemas import (
    Decision,
    PagedTransactions,
    ReviewRequest,
    ReviewStatus,
    TransactionOut,
)
from app.security import get_caller_role, require_analyst

router = APIRouter(
    prefix="/api/v1/transactions",
    tags=["transactions"],
    dependencies=[Depends(get_caller_role)],
)


@router.get("", response_model=PagedTransactions)
def list_transactions(
    db: Annotated[Session, Depends(get_db)],
    account_id: Annotated[str | None, Query(max_length=64)] = None,
    decision: Decision | None = None,
    review_status: ReviewStatus | None = None,
    min_score: Annotated[float | None, Query(ge=0, le=1)] = None,
    max_score: Annotated[float | None, Query(ge=0, le=1)] = None,
    from_time: AwareDatetime | None = None,
    to_time: AwareDatetime | None = None,
    page: Annotated[int, Query(ge=1)] = 1,
    page_size: Annotated[int, Query(ge=1, le=100)] = 20,
):
    return services.list_transactions(
        db,
        account_id=account_id,
        decision=decision,
        review_status=review_status,
        min_score=min_score,
        max_score=max_score,
        from_time=from_time,
        to_time=to_time,
        page=page,
        page_size=page_size,
    )


@router.get("/{transaction_uuid}", response_model=TransactionOut)
def get_transaction(transaction_uuid: uuid.UUID, db: Annotated[Session, Depends(get_db)]):
    return services.get_transaction(db, transaction_uuid)


@router.post(
    "/{transaction_uuid}/review",
    response_model=TransactionOut,
    dependencies=[Depends(require_analyst)],
)
def review_transaction(
    transaction_uuid: uuid.UUID,
    request: ReviewRequest,
    db: Annotated[Session, Depends(get_db)],
):
    return services.review_transaction(db, transaction_uuid, request)
