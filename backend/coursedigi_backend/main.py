"""ASGI entry point: `uvicorn coursedigi_backend.main:app`. Reads DATABASE_URL / CORS_ORIGINS."""
from .api import create_app

app = create_app()
