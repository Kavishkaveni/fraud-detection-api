import argparse
import csv
from pathlib import Path

import numpy as np

from app.features import CHANNELS, FEATURE_NAMES, MERCHANT_CATEGORIES

# Order follows MERCHANT_CATEGORIES and CHANNELS.
GENUINE_MERCHANT_P = [0.30, 0.18, 0.12, 0.04, 0.05, 0.17, 0.01, 0.005, 0.085, 0.04]
FRAUD_MERCHANT_P = [0.04, 0.03, 0.03, 0.12, 0.22, 0.22, 0.08, 0.10, 0.12, 0.04]
GENUINE_CHANNEL_P = [0.55, 0.20, 0.10, 0.15]
FRAUD_CHANNEL_P = [0.15, 0.55, 0.15, 0.15]

GENUINE = {
    "amount": (8.0, 1.0),
    "ratio": (0.0, 0.5),
    "count_1h": 0.3,
    "count_24h": 2.0,
    "new_device": 0.05,
    "foreign": 0.03,
}
FRAUD = {
    "amount": (9.4, 1.2),
    "ratio": (1.3, 0.8),
    "count_1h": 2.5,
    "count_24h": 6.0,
    "new_device": 0.6,
    "foreign": 0.4,
}


def _normalise(p: list[float]) -> np.ndarray:
    values = np.array(p, dtype=float)
    return values / values.sum()


def _segment(rng: np.random.Generator, n: int, fraud: bool) -> np.ndarray:
    p = FRAUD if fraud else GENUINE
    amount = rng.lognormal(*p["amount"], n).clip(50, 5_000_000).round(2)
    ratio = rng.lognormal(*p["ratio"], n).round(4)
    count_1h = rng.poisson(p["count_1h"], n)
    count_24h = count_1h + rng.poisson(p["count_24h"], n)
    if fraud:
        hour_p = _normalise([3 if h < 6 else 1 for h in range(24)])
        hour = rng.choice(24, n, p=hour_p)
    else:
        hour = np.round(rng.normal(14, 4, n)).astype(int) % 24
    new_device = rng.random(n) < p["new_device"]
    foreign = rng.random(n) < p["foreign"]
    merchant = rng.choice(
        len(MERCHANT_CATEGORIES), n, p=_normalise(FRAUD_MERCHANT_P if fraud else GENUINE_MERCHANT_P)
    )
    channel = rng.choice(
        len(CHANNELS), n, p=_normalise(FRAUD_CHANNEL_P if fraud else GENUINE_CHANNEL_P)
    )
    return np.column_stack(
        [amount, ratio, count_1h, count_24h, hour, new_device, foreign, merchant, channel]
    ).astype(float)


def generate(rows: int = 100_000, fraud_rate: float = 0.03, seed: int = 42):
    rng = np.random.default_rng(seed)
    fraud_rows = int(rows * fraud_rate)
    genuine_rows = rows - fraud_rows
    x = np.vstack([_segment(rng, genuine_rows, False), _segment(rng, fraud_rows, True)])
    # Labels are noisy on purpose: some fraud looks normal and some normal spending looks risky.
    y = np.concatenate([rng.random(genuine_rows) < 0.002, rng.random(fraud_rows) < 0.85]).astype(
        int
    )
    order = rng.permutation(rows)
    return x[order], y[order]


def main() -> None:
    parser = argparse.ArgumentParser(description="Write the synthetic transactions dataset to CSV.")
    parser.add_argument("--rows", type=int, default=100_000)
    parser.add_argument("--seed", type=int, default=42)
    parser.add_argument("--output", default="data/transactions.csv")
    args = parser.parse_args()

    x, y = generate(args.rows, seed=args.seed)
    output = Path(args.output)
    output.parent.mkdir(parents=True, exist_ok=True)
    with output.open("w", newline="") as file:
        writer = csv.writer(file)
        writer.writerow([*FEATURE_NAMES, "is_fraud"])
        for row, label in zip(x, y, strict=True):
            values = list(row)
            values[7] = MERCHANT_CATEGORIES[int(values[7])].value
            values[8] = CHANNELS[int(values[8])].value
            writer.writerow([*values, int(label)])
    print(f"Wrote {len(y)} rows ({y.sum()} fraud) to {output}")


if __name__ == "__main__":
    main()
