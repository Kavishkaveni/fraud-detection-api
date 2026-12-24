import uuid
from datetime import datetime
from decimal import Decimal
from enum import StrEnum

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field

from app.features import Channel, MerchantCategory

ID_PATTERN = r"^[A-Za-z0-9._:-]+$"


class ApiModel(BaseModel):
    model_config = ConfigDict(protected_namespaces=(), from_attributes=True)


class Decision(StrEnum):
    APPROVE = "approve"
    REVIEW = "review"
    DECLINE = "decline"


class ReviewLabel(StrEnum):
    FRAUD = "fraud"
    GENUINE = "genuine"


class ReviewStatus(StrEnum):
    UNREVIEWED = "unreviewed"
    FRAUD = "fraud"
    GENUINE = "genuine"


class ScoreRequest(ApiModel):
    transaction_id: str = Field(min_length=1, max_length=64, pattern=ID_PATTERN)
    account_id: str = Field(min_length=1, max_length=64, pattern=ID_PATTERN)
    amount: Decimal = Field(gt=0, max_digits=18, decimal_places=2)
    currency: str = Field(pattern=r"^[A-Z]{3}$")
    merchant_category: MerchantCategory
    channel: Channel
    country: str = Field(pattern=r"^[A-Z]{2}$")
    home_country: str = Field(pattern=r"^[A-Z]{2}$")
    device_id: str | None = Field(default=None, min_length=1, max_length=128)
    transaction_time: AwareDatetime

    model_config = ConfigDict(
        protected_namespaces=(),
        json_schema_extra={
            "example": {
                "transaction_id": "TXN-100245",
                "account_id": "ACC-2001",
                "amount": 185000.00,
                "currency": "LKR",
                "merchant_category": "electronics",
                "channel": "online",
                "country": "AE",
                "home_country": "LK",
                "device_id": "device-9f2c",
                "transaction_time": "2026-12-14T01:42:00+05:30",
            }
        },
    )


class Reason(ApiModel):
    code: str
    message: str


class ScoreResponse(ApiModel):
    id: uuid.UUID
    transaction_id: str
    account_id: str
    score: float
    decision: Decision
    reasons: list[Reason]
    features: dict
    model_version: str
    created_at: datetime


class TransactionOut(ScoreResponse):
    amount: Decimal
    currency: str
    merchant_category: str
    channel: str
    country: str
    home_country: str
    device_id: str | None
    transaction_time: datetime
    review_label: ReviewLabel | None
    reviewed_by: str | None
    review_note: str | None
    reviewed_at: datetime | None


class PagedTransactions(ApiModel):
    items: list[TransactionOut]
    page: int
    page_size: int
    total: int
    total_pages: int


class ReviewRequest(ApiModel):
    label: ReviewLabel
    reviewer: str = Field(min_length=1, max_length=64)
    note: str | None = Field(default=None, max_length=500)


class Thresholds(ApiModel):
    review: float
    decline: float


class ModelInfo(ApiModel):
    version: str
    algorithm: str
    trained_at: str
    features: list[str]
    thresholds: Thresholds
    metrics: dict
