# CourseDigi recommendation API. Build from the REPO ROOT so shared/ data can be mounted:
#   docker compose -f backend/docker-compose.yml up --build
FROM python:3.11-slim

ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app/backend

COPY pyproject.toml README.md alembic.ini ./
COPY coursedigi_backend ./coursedigi_backend
RUN pip install .

# shared/ and scraper/exports/ are mounted read-only at /app/shared and /app/scraper/exports
ENV COURSEDIGI_SKILLS_YAML=/app/shared/taxonomy/skills.yaml \
    COURSEDIGI_ROLES_YAML=/app/shared/taxonomy/roles.yaml \
    COURSEDIGI_CITIES_JSON=/app/shared/reference/cities.json \
    COURSEDIGI_CURATED_DIR=/app/shared/curated \
    COURSEDIGI_EXPORTS_DIR=/app/scraper/exports

EXPOSE 8000
# Migrate on start (idempotent), then serve. Data loading is an explicit step (see README).
CMD ["sh", "-c", "coursedigi-backend db upgrade && uvicorn coursedigi_backend.main:app --host 0.0.0.0 --port 8000"]
