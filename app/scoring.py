import json
from pathlib import Path

import joblib
import numpy as np

from app.config import Settings
from app.features import FEATURE_NAMES, RISKY_MERCHANT_CATEGORIES, to_vector
from app.schemas import Decision

NIGHT_HOURS = range(0, 6)


class FraudModel:
    def __init__(self, bundle: dict, metrics: dict):
        if bundle.get("feature_names") != FEATURE_NAMES:
            raise RuntimeError("The model file was trained with a different feature list.")
        self._model = bundle["model"]
        self.version: str = bundle["version"]
        self.algorithm: str = bundle["algorithm"]
        self.trained_at: str = bundle["trained_at"]
        self.metrics = metrics

    @classmethod
    def load(cls, model_path: str, metrics_path: str) -> "FraudModel":
        bundle = joblib.load(model_path)
        metrics_file = Path(metrics_path)
        metrics = json.loads(metrics_file.read_text()) if metrics_file.exists() else {}
        return cls(bundle, metrics)

    def predict(self, features: dict) -> float:
        vector = np.array([to_vector(features)], dtype=float)
        return float(self._model.predict_proba(vector)[0, 1])


def decide(score: float, settings: Settings) -> Decision:
    if score >= settings.decline_threshold:
        return Decision.DECLINE
    if score >= settings.review_threshold:
        return Decision.REVIEW
    return Decision.APPROVE


def explain(features: dict, settings: Settings) -> list[dict]:
    checks = [
        (
            features["amount_to_avg_ratio"] >= 3,
            "AMOUNT_FAR_ABOVE_AVERAGE",
            f"Amount is {features['amount_to_avg_ratio']:.1f}x the account's 30-day average.",
        ),
        (
            features["amount"] >= settings.high_amount_threshold,
            "HIGH_AMOUNT",
            "Amount is above the high-value limit.",
        ),
        (
            features["tx_count_1h"] >= 3,
            "MANY_TRANSACTIONS_LAST_HOUR",
            f"{features['tx_count_1h']} transactions on this account in the last hour.",
        ),
        (
            features["tx_count_24h"] >= 10,
            "MANY_TRANSACTIONS_LAST_DAY",
            f"{features['tx_count_24h']} transactions on this account in the last 24 hours.",
        ),
        (features["is_new_device"], "NEW_DEVICE", "First transaction from this device."),
        (
            features["is_foreign"],
            "FOREIGN_COUNTRY",
            "Country differs from the account's home country.",
        ),
        (
            features["hour_of_day"] in NIGHT_HOURS,
            "UNUSUAL_HOUR",
            "Transaction made between midnight and 6 AM.",
        ),
        (
            features["merchant_category"] in RISKY_MERCHANT_CATEGORIES,
            "RISKY_MERCHANT_CATEGORY",
            f"Merchant category '{features['merchant_category']}' has a high fraud rate.",
        ),
    ]
    return [{"code": code, "message": message} for matched, code, message in checks if matched]
