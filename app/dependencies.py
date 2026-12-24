from fastapi import Request

from app.scoring import FraudModel


def get_model(request: Request) -> FraudModel:
    return request.app.state.fraud_model
