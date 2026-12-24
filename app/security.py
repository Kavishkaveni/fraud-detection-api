import hmac
from enum import StrEnum
from typing import Annotated

from fastapi import Depends, Security
from fastapi.security import APIKeyHeader

from app.config import Settings, get_settings
from app.errors import AuthenticationError, ForbiddenError

api_key_header = APIKeyHeader(name="X-API-Key", auto_error=False)


class Role(StrEnum):
    CLIENT = "client"
    ANALYST = "analyst"


def _matches(candidate: str, keys: list[str]) -> bool:
    found = False
    for key in keys:
        found |= hmac.compare_digest(candidate.encode(), key.encode())
    return found


def get_caller_role(
    api_key: Annotated[str | None, Security(api_key_header)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> Role:
    if not api_key:
        raise AuthenticationError("Missing API key. Send it in the X-API-Key header.")
    if _matches(api_key, settings.analyst_keys):
        return Role.ANALYST
    if _matches(api_key, settings.client_keys):
        return Role.CLIENT
    raise AuthenticationError("Invalid API key.")


def require_analyst(role: Annotated[Role, Depends(get_caller_role)]) -> Role:
    if role != Role.ANALYST:
        raise ForbiddenError("This action needs an analyst API key.")
    return role
