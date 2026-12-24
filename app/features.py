from dataclasses import dataclass
from datetime import datetime
from enum import StrEnum


class MerchantCategory(StrEnum):
    GROCERY = "grocery"
    RESTAURANT = "restaurant"
    FUEL = "fuel"
    TRAVEL = "travel"
    ELECTRONICS = "electronics"
    ONLINE_RETAIL = "online_retail"
    GAMBLING = "gambling"
    CRYPTO = "crypto"
    CASH_WITHDRAWAL = "cash_withdrawal"
    OTHER = "other"


class Channel(StrEnum):
    POS = "pos"
    ONLINE = "online"
    ATM = "atm"
    MOBILE = "mobile"


MERCHANT_CATEGORIES = list(MerchantCategory)
CHANNELS = list(Channel)
RISKY_MERCHANT_CATEGORIES = {MerchantCategory.GAMBLING, MerchantCategory.CRYPTO}

FEATURE_NAMES = [
    "amount",
    "amount_to_avg_ratio",
    "tx_count_1h",
    "tx_count_24h",
    "hour_of_day",
    "is_new_device",
    "is_foreign",
    "merchant_category",
    "channel",
]
CATEGORICAL_FEATURES = ["merchant_category", "channel"]


@dataclass(frozen=True)
class AccountHistory:
    count_1h: int
    count_24h: int
    count_30d: int
    avg_amount_30d: float | None
    device_seen: bool


def build_features(
    amount: float,
    merchant_category: MerchantCategory,
    channel: Channel,
    country: str,
    home_country: str,
    device_id: str | None,
    transaction_time: datetime,
    history: AccountHistory,
) -> dict:
    ratio = amount / history.avg_amount_30d if history.count_30d and history.avg_amount_30d else 1.0
    return {
        "amount": round(amount, 2),
        "amount_to_avg_ratio": round(ratio, 4),
        "tx_count_1h": history.count_1h,
        "tx_count_24h": history.count_24h,
        "hour_of_day": transaction_time.hour,
        "is_new_device": bool(device_id) and not history.device_seen,
        "is_foreign": country != home_country,
        "merchant_category": MerchantCategory(merchant_category).value,
        "channel": Channel(channel).value,
    }


def to_vector(features: dict) -> list[float]:
    return [
        float(features["amount"]),
        float(features["amount_to_avg_ratio"]),
        float(features["tx_count_1h"]),
        float(features["tx_count_24h"]),
        float(features["hour_of_day"]),
        float(features["is_new_device"]),
        float(features["is_foreign"]),
        float(MERCHANT_CATEGORIES.index(MerchantCategory(features["merchant_category"]))),
        float(CHANNELS.index(Channel(features["channel"]))),
    ]
