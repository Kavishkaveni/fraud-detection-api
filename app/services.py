import math
import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.config import Settings
from app.errors import InvalidRequestError, NotFoundError
from app.features import AccountHistory, build_features
from app.models import ScoredTransaction
from app.schemas import Decision, ReviewRequest, ReviewStatus, ScoreRequest
from app.scoring import FraudModel, decide, explain


def _find_by_transaction_id(db: Session, transaction_id: str) -> ScoredTransaction | None:
    return db.scalar(
        select(ScoredTransaction).where(ScoredTransaction.transaction_id == transaction_id)
    )


def _load_history(
    db: Session, account_id: str, device_id: str | None, at: datetime
) -> AccountHistory:
    tx = ScoredTransaction
    count_1h, count_24h, count_30d, avg_30d = db.execute(
        select(
            func.count().filter(tx.transaction_time >= at - timedelta(hours=1)),
            func.count().filter(tx.transaction_time >= at - timedelta(hours=24)),
            func.count(),
            func.avg(tx.amount),
        ).where(
            tx.account_id == account_id,
            tx.transaction_time >= at - timedelta(days=30),
            tx.transaction_time < at,
        )
    ).one()

    device_seen = False
    if device_id:
        device_seen = db.scalar(
            select(
                exists().where(
                    tx.account_id == account_id,
                    tx.device_id == device_id,
                    tx.transaction_time < at,
                )
            )
        )

    return AccountHistory(
        count_1h=count_1h,
        count_24h=count_24h,
        count_30d=count_30d,
        avg_amount_30d=float(avg_30d) if avg_30d is not None else None,
        device_seen=bool(device_seen),
    )


def score_transaction(
    db: Session, model: FraudModel, settings: Settings, request: ScoreRequest
) -> tuple[ScoredTransaction, bool]:
    existing = _find_by_transaction_id(db, request.transaction_id)
    if existing:
        return existing, False

    at = request.transaction_time
    history = _load_history(db, request.account_id, request.device_id, at)
    features = build_features(
        amount=float(request.amount),
        merchant_category=request.merchant_category,
        channel=request.channel,
        country=request.country,
        home_country=request.home_country,
        device_id=request.device_id,
        transaction_time=at,
        history=history,
    )
    score = round(model.predict(features), 4)

    record = ScoredTransaction(
        transaction_id=request.transaction_id,
        account_id=request.account_id,
        amount=request.amount,
        currency=request.currency,
        merchant_category=request.merchant_category.value,
        channel=request.channel.value,
        country=request.country,
        home_country=request.home_country,
        device_id=request.device_id,
        transaction_time=at,
        features=features,
        score=score,
        decision=decide(score, settings).value,
        reasons=explain(features, settings),
        model_version=model.version,
    )
    db.add(record)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        existing = _find_by_transaction_id(db, request.transaction_id)
        if existing is None:
            raise
        return existing, False
    db.refresh(record)
    return record, True


def get_transaction(db: Session, transaction_uuid: uuid.UUID) -> ScoredTransaction:
    record = db.get(ScoredTransaction, transaction_uuid)
    if record is None:
        raise NotFoundError("Scored transaction not found.")
    return record


def list_transactions(
    db: Session,
    *,
    account_id: str | None,
    decision: Decision | None,
    review_status: ReviewStatus | None,
    min_score: float | None,
    max_score: float | None,
    from_time: datetime | None,
    to_time: datetime | None,
    page: int,
    page_size: int,
) -> dict:
    problems = []
    if min_score is not None and max_score is not None and min_score > max_score:
        problems.append({"field": "min_score", "message": "min_score must not be above max_score"})
    if from_time and to_time and from_time > to_time:
        problems.append({"field": "from_time", "message": "from_time must be before to_time"})
    if problems:
        raise InvalidRequestError("The filters are not valid.", problems)

    tx = ScoredTransaction
    conditions = []
    if account_id:
        conditions.append(tx.account_id == account_id)
    if decision:
        conditions.append(tx.decision == decision.value)
    if review_status == ReviewStatus.UNREVIEWED:
        conditions.append(tx.review_label.is_(None))
    elif review_status:
        conditions.append(tx.review_label == review_status.value)
    if min_score is not None:
        conditions.append(tx.score >= min_score)
    if max_score is not None:
        conditions.append(tx.score <= max_score)
    if from_time:
        conditions.append(tx.transaction_time >= from_time)
    if to_time:
        conditions.append(tx.transaction_time <= to_time)

    total = db.scalar(select(func.count()).select_from(tx).where(*conditions)) or 0
    items = db.scalars(
        select(tx)
        .where(*conditions)
        .order_by(tx.transaction_time.desc(), tx.id.desc())
        .offset((page - 1) * page_size)
        .limit(page_size)
    ).all()
    return {
        "items": items,
        "page": page,
        "page_size": page_size,
        "total": total,
        "total_pages": math.ceil(total / page_size) if total else 0,
    }


def review_transaction(
    db: Session, transaction_uuid: uuid.UUID, request: ReviewRequest
) -> ScoredTransaction:
    record = get_transaction(db, transaction_uuid)
    record.review_label = request.label.value
    record.reviewed_by = request.reviewer
    record.review_note = request.note
    record.reviewed_at = datetime.now(UTC)
    db.commit()
    db.refresh(record)
    return record
