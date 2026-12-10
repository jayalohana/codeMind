"""Response schemas (DTOs) for the HTTP layer."""

from pydantic import BaseModel


class HealthResponse(BaseModel):
    """Payload returned by `GET /health`."""

    status: str
    service: str
    version: str
