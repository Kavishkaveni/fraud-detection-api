# Transaction Fraud Detection API

[![build](https://github.com/Kavishkaveni/fraud-detection-api/actions/workflows/build.yml/badge.svg)](https://github.com/Kavishkaveni/fraud-detection-api/actions/workflows/build.yml)

A REST API that scores card and account transactions for fraud risk, built with **FastAPI**, **scikit-learn** and **PostgreSQL**.

A payment or banking service sends a transaction before it approves it. The API returns a fraud probability, a decision (`approve`, `review` or `decline`) and readable reason codes. Every scored transaction is stored, so analysts can search the history and mark each case as fraud or genuine.

## Features

- **Real-time scoring**: `POST /api/v1/score` builds features from the request and the account's stored history, then runs a gradient boosting model.
- **Behaviour features**: amount compared with the account's 30-day average, transactions in the last hour and day, first use of a device, foreign country, hour of day, merchant category and channel.
- **Explainable results**: reason codes such as `AMOUNT_FAR_ABOVE_AVERAGE`, `NEW_DEVICE` and `FOREIGN_COUNTRY` come with every score.
- **Configurable decisions**: review and decline thresholds come from environment variables, with no code change.
- **Idempotent**: sending the same `transaction_id` again returns the stored result (`200`) and never scores it twice.
- **History and filters**: list scored transactions with pagination and filters by account, decision, review status, score range and time range.
- **Analyst review**: analysts label a scored transaction as `fraud` or `genuine`. These labels are the training data for the next model.
- **API key roles**: client keys can score and read; analyst keys can also review.
- **One error format**: every error returns the same JSON shape with a `trace_id`, which also comes back in the `X-Request-ID` header.
- **Ops ready**: Docker Compose (API + PostgreSQL), Alembic migrations, `/health` with a database check, and a GitHub Actions build that lints, trains the model and runs a smoke test.

## Tech stack

| Area | Choice |
| --- | --- |
| API | Python 3.13, FastAPI, Pydantic v2, pydantic-settings |
| Data | PostgreSQL 16, SQLAlchemy 2, Alembic |
| ML | scikit-learn `HistGradientBoostingClassifier`, NumPy, joblib |
| DevOps | Docker, Docker Compose, GitHub Actions, Ruff |

## How scoring works

1. The client sends the transaction (amount, merchant category, channel, country, device and time).
2. The API reads the account's earlier transactions from the database and builds 9 features.

| Feature | Meaning |
| --- | --- |
| `amount` | Transaction amount |
| `amount_to_avg_ratio` | Amount divided by the account's average over the last 30 days (1.0 when there is no history) |
| `tx_count_1h` / `tx_count_24h` | Earlier transactions on the account in the last 1 hour and 24 hours |
| `hour_of_day` | Hour taken from `transaction_time`, so send local time with its offset |
| `is_new_device` | `device_id` has never been seen on this account |
| `is_foreign` | `country` differs from `home_country` |
| `merchant_category` / `channel` | Categorical features |

3. The model returns a probability from 0 to 1.
4. The decision follows the thresholds: `score >= DECLINE_THRESHOLD` is `decline`, `score >= REVIEW_THRESHOLD` is `review`, and anything lower is `approve`.
5. Reason codes explain which risk signals were present.

### Model and data

There is no public transactions dataset that has usable, named features and a clear licence. The popular Kaggle credit card dataset, for example, only has anonymised columns `V1` to `V28`, which an API could not take as input. So `ml/generate_data.py` generates a **synthetic dataset** of 100,000 transactions (about 2.7% fraud), with realistic patterns and some label noise on purpose.

Results on the 20% hold-out set (`models/metrics.json`):

| Metric | Value |
| --- | --- |
| ROC AUC | 0.948 |
| Average precision | 0.784 |
| Precision / recall at 0.5 (review) | 0.82 / 0.83 |
| Precision / recall at 0.8 (decline) | 0.85 / 0.63 |

Because the data is synthetic, these numbers show that the pipeline works. They do not show real-world accuracy. With real data, the analyst labels from the review endpoint would be the source for retraining.

## Project structure

```
app/
├── main.py            App factory, startup model loading
├── config.py          Settings from environment variables
├── database.py        Engine, session, naming conventions
├── models.py          ScoredTransaction table
├── schemas.py         Request and response models
├── features.py        Feature definitions and builder
├── scoring.py         Model wrapper, decisions and reason codes
├── services.py        Scoring, history, listing and review logic
├── security.py        API key roles
├── errors.py          Error types, handlers and request trace id
└── routers/           health, scoring, transactions, model
ml/
├── generate_data.py   Synthetic dataset generator
└── train.py           Trains the model and writes metrics
models/                Trained model and metrics
alembic/               Database migration
```

## Run with Docker (recommended)

You need Docker Desktop.

```bash
git clone https://github.com/Kavishkaveni/fraud-detection-api.git
cd fraud-detection-api
docker compose up --build
```

- API: http://localhost:8000
- Swagger UI: http://localhost:8000/docs
- Development keys: `dev-client-key` (client) and `dev-analyst-key` (analyst)

The API runs the database migration when it starts. To use your own keys, copy `.env.example` to `.env` and change the values before running Compose.

## Run locally

You need Python 3.13 and a PostgreSQL database.

```bash
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env             # then set DATABASE_URL and the API keys
alembic upgrade head
uvicorn app.main:app --reload
```

## Retrain the model

```bash
python -m ml.train                       # writes models/fraud_model.joblib and models/metrics.json
python -m ml.generate_data               # optional: writes data/transactions.csv to explore
```

Training is seeded, so the same settings give the same model.

## API

All endpoints except `/health` need the `X-API-Key` header.

| Method | Endpoint | Who | Purpose |
| --- | --- | --- | --- |
| GET | `/health` | Anyone | API and database status |
| POST | `/api/v1/score` | Client, analyst | Score and store a transaction |
| GET | `/api/v1/transactions` | Client, analyst | List scored transactions with filters and pagination |
| GET | `/api/v1/transactions/{id}` | Client, analyst | One scored transaction |
| POST | `/api/v1/transactions/{id}/review` | Analyst | Label a transaction as fraud or genuine |
| GET | `/api/v1/model` | Client, analyst | Model version, thresholds and metrics |

### Score a transaction

```bash
curl -X POST http://localhost:8000/api/v1/score \
  -H "X-API-Key: dev-client-key" \
  -H "Content-Type: application/json" \
  -d '{
    "transaction_id": "TXN-100245",
    "account_id": "ACC-2001",
    "amount": 185000.00,
    "currency": "LKR",
    "merchant_category": "electronics",
    "channel": "online",
    "country": "AE",
    "home_country": "LK",
    "device_id": "device-9f2c",
    "transaction_time": "2026-12-12T02:30:00+05:30"
  }'
```

Response `201 Created` (here the account had several normal grocery payments before, then three online payments within the hour):

```json
{
  "id": "6c0e6c51-2f0b-4b8e-9b0a-6f3a51f3c0d2",
  "transaction_id": "TXN-100245",
  "account_id": "ACC-2001",
  "score": 0.9722,
  "decision": "decline",
  "reasons": [
    {"code": "AMOUNT_FAR_ABOVE_AVERAGE", "message": "Amount is 36.7x the account's 30-day average."},
    {"code": "HIGH_AMOUNT", "message": "Amount is above the high-value limit."},
    {"code": "MANY_TRANSACTIONS_LAST_HOUR", "message": "3 transactions on this account in the last hour."},
    {"code": "NEW_DEVICE", "message": "First transaction from this device."},
    {"code": "FOREIGN_COUNTRY", "message": "Country differs from the account's home country."},
    {"code": "UNUSUAL_HOUR", "message": "Transaction made between midnight and 6 AM."}
  ],
  "features": {
    "amount": 185000.0,
    "amount_to_avg_ratio": 36.7329,
    "tx_count_1h": 3,
    "tx_count_24h": 3,
    "hour_of_day": 2,
    "is_new_device": true,
    "is_foreign": true,
    "merchant_category": "electronics",
    "channel": "online"
  },
  "model_version": "1.0.0",
  "created_at": "2026-12-14T05:19:41.512Z"
}
```

Allowed values:

- `merchant_category`: `grocery`, `restaurant`, `fuel`, `travel`, `electronics`, `online_retail`, `gambling`, `crypto`, `cash_withdrawal`, `other`
- `channel`: `pos`, `online`, `atm`, `mobile`
- `transaction_time` must include a time zone offset.

### List and filter

```bash
curl "http://localhost:8000/api/v1/transactions?decision=decline&min_score=0.8&from_time=2026-12-01T00:00:00%2B05:30&page=1&page_size=20" \
  -H "X-API-Key: dev-client-key"
```

Filters: `account_id`, `decision`, `review_status` (`unreviewed`, `fraud`, `genuine`), `min_score`, `max_score`, `from_time`, `to_time`, `page`, `page_size` (up to 100). Results are newest first.

```json
{
  "items": [ { "...": "scored transaction" } ],
  "page": 1,
  "page_size": 20,
  "total": 1,
  "total_pages": 1
}
```

### Review a transaction (analyst)

```bash
curl -X POST http://localhost:8000/api/v1/transactions/6c0e6c51-2f0b-4b8e-9b0a-6f3a51f3c0d2/review \
  -H "X-API-Key: dev-analyst-key" \
  -H "Content-Type: application/json" \
  -d '{"label": "fraud", "reviewer": "analyst.kavi", "note": "Customer confirmed the card was stolen"}'
```

### Model information

```bash
curl http://localhost:8000/api/v1/model -H "X-API-Key: dev-client-key"
```

### Error format

Every error uses the same shape:

```json
{
  "error": {
    "code": "validation_error",
    "message": "The request is not valid.",
    "details": [{"field": "transaction_time", "message": "Field required"}],
    "trace_id": "86cf84f559bc4180b96256bd9b6fc6ca"
  }
}
```

Codes: `validation_error` (422), `unauthorized` (401), `forbidden` (403), `not_found` (404), `internal_error` (500). If the client sends an `X-Request-ID` header, that value is used as the `trace_id`.

## Configuration

| Variable | Default | Meaning |
| --- | --- | --- |
| `DATABASE_URL` | `postgresql+psycopg://fraud:fraud@localhost:5432/fraud` | Database connection |
| `CLIENT_API_KEYS` | empty | Comma-separated keys that can score and read |
| `ANALYST_API_KEYS` | empty | Comma-separated keys that can also review |
| `REVIEW_THRESHOLD` | `0.5` | Score from which a transaction goes to review |
| `DECLINE_THRESHOLD` | `0.8` | Score from which a transaction is declined |
| `HIGH_AMOUNT_THRESHOLD` | `100000` | Amount that adds the `HIGH_AMOUNT` reason |
| `MODEL_PATH` / `METRICS_PATH` | `models/...` | Model and metrics files |
| `LOG_LEVEL` | `INFO` | Logging level |

The API refuses to start if no API keys are set.

## Using it from the Mini Banking API

This service is built to sit next to my [Mini Banking API](https://github.com/Kavishkaveni/mini-banking-api) (.NET). Before a transfer or withdrawal, the banking API can call `/api/v1/score` and act on the decision:

```csharp
var response = await http.PostAsJsonAsync("api/v1/score", new
{
    transaction_id = transferId.ToString(),
    account_id = fromAccount.AccountNumber,
    amount,
    currency = fromAccount.Currency,
    merchant_category = "other",
    channel = "online",
    country = "LK",
    home_country = "LK",
    device_id = deviceId,
    transaction_time = DateTimeOffset.Now
});
var result = await response.Content.ReadFromJsonAsync<FraudScore>();

if (result!.Decision == "decline")
    throw new BusinessRuleException("Transfer blocked by fraud checks.");
```

Because scoring is idempotent on `transaction_id`, the banking API can safely retry the call after a timeout.

## Notes and limits

- Amounts are compared as plain numbers. A multi-currency setup would convert to one currency before scoring.
- The model file is loaded with joblib, so only load model files you trained yourself.
- Thresholds are a business choice: a lower review threshold catches more fraud but sends more genuine customers to review.
