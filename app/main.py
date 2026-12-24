import logging
from contextlib import asynccontextmanager

from fastapi import FastAPI

from app.config import get_settings
from app.errors import add_trace_id, register_exception_handlers
from app.routers import health, model_info, scoring, transactions
from app.scoring import FraudModel


@asynccontextmanager
async def lifespan(app: FastAPI):
    settings = get_settings()
    if not settings.client_keys and not settings.analyst_keys:
        raise RuntimeError("Set CLIENT_API_KEYS or ANALYST_API_KEYS before starting the API.")
    app.state.fraud_model = FraudModel.load(settings.model_path, settings.metrics_path)
    logging.getLogger("fraud_api").info("Loaded fraud model %s", app.state.fraud_model.version)
    yield


def create_app() -> FastAPI:
    settings = get_settings()
    logging.basicConfig(level=settings.log_level.upper())

    app = FastAPI(
        title=settings.app_name,
        version="1.0.0",
        description="Scores card and account transactions for fraud risk.",
        lifespan=lifespan,
    )
    app.middleware("http")(add_trace_id)
    register_exception_handlers(app)
    app.include_router(health.router)
    app.include_router(scoring.router)
    app.include_router(transactions.router)
    app.include_router(model_info.router)
    return app


app = create_app()
