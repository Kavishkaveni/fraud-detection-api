from functools import lru_cache

from pydantic import Field, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def _split(value: str) -> list[str]:
    return [item.strip() for item in value.split(",") if item.strip()]


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore", protected_namespaces=())

    app_name: str = "Fraud Detection API"
    database_url: str = "postgresql+psycopg://fraud:fraud@localhost:5432/fraud"
    client_api_keys: str = ""
    analyst_api_keys: str = ""
    model_path: str = "models/fraud_model.joblib"
    metrics_path: str = "models/metrics.json"
    review_threshold: float = Field(0.5, ge=0, le=1)
    decline_threshold: float = Field(0.8, ge=0, le=1)
    high_amount_threshold: float = Field(100_000, gt=0)
    log_level: str = "INFO"

    @model_validator(mode="after")
    def check_thresholds(self) -> "Settings":
        if self.review_threshold > self.decline_threshold:
            raise ValueError("REVIEW_THRESHOLD must not be higher than DECLINE_THRESHOLD")
        return self

    @property
    def client_keys(self) -> list[str]:
        return _split(self.client_api_keys)

    @property
    def analyst_keys(self) -> list[str]:
        return _split(self.analyst_api_keys)


@lru_cache
def get_settings() -> Settings:
    return Settings()
