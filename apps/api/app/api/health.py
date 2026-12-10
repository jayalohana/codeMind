"""Health-check route: `GET /health`."""

from fastapi import APIRouter

from app.models.health import HealthResponse

router = APIRouter(tags=["health"])

SERVICE_NAME = "codemind-api"
SERVICE_VERSION = "0.1.0"


@router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    """Report that the API process is up and responding."""
    return HealthResponse(status="ok", service=SERVICE_NAME, version=SERVICE_VERSION)
