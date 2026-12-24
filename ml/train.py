import argparse
import json
from datetime import UTC, datetime
from pathlib import Path

import joblib
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.metrics import (
    average_precision_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.model_selection import train_test_split

from app.config import get_settings
from app.features import CATEGORICAL_FEATURES, FEATURE_NAMES
from ml.generate_data import generate

MODEL_VERSION = "1.0.0"


def _at_threshold(y_true, proba, threshold: float) -> dict:
    predicted = (proba >= threshold).astype(int)
    return {
        "threshold": threshold,
        "precision": round(float(precision_score(y_true, predicted, zero_division=0)), 4),
        "recall": round(float(recall_score(y_true, predicted, zero_division=0)), 4),
        "flagged_share": round(float(predicted.mean()), 4),
    }


def main() -> None:
    settings = get_settings()
    parser = argparse.ArgumentParser(description="Train the fraud scoring model.")
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--model-path", default=settings.model_path)
    parser.add_argument("--metrics-path", default=settings.metrics_path)
    args = parser.parse_args()

    x, y = generate(args.rows, seed=args.seed)
    x_train, x_test, y_train, y_test = train_test_split(
        x, y, test_size=0.2, stratify=y, random_state=args.seed
    )

    model = HistGradientBoostingClassifier(
        categorical_features=[FEATURE_NAMES.index(name) for name in CATEGORICAL_FEATURES],
        max_iter=300,
        learning_rate=0.05,
        max_leaf_nodes=31,
        l2_regularization=1.0,
        early_stopping=False,
        random_state=args.seed,
    )
    model.fit(x_train, y_train)
    proba = model.predict_proba(x_test)[:, 1]

    trained_at = datetime.now(UTC).isoformat(timespec="seconds")
    metrics = {
        "dataset": "synthetic (ml/generate_data.py)",
        "train_rows": int(len(y_train)),
        "test_rows": int(len(y_test)),
        "fraud_rate": round(float(y.mean()), 4),
        "roc_auc": round(float(roc_auc_score(y_test, proba)), 4),
        "average_precision": round(float(average_precision_score(y_test, proba)), 4),
        "review_threshold": _at_threshold(y_test, proba, settings.review_threshold),
        "decline_threshold": _at_threshold(y_test, proba, settings.decline_threshold),
    }
    bundle = {
        "model": model,
        "version": MODEL_VERSION,
        "algorithm": "HistGradientBoostingClassifier",
        "trained_at": trained_at,
        "feature_names": FEATURE_NAMES,
    }

    Path(args.model_path).parent.mkdir(parents=True, exist_ok=True)
    joblib.dump(bundle, args.model_path, compress=3)
    Path(args.metrics_path).write_text(json.dumps(metrics, indent=2) + "\n")
    print(json.dumps(metrics, indent=2))


if __name__ == "__main__":
    main()
