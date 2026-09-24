# One container for Render (or any Docker host): the recommendation API + the admin UI + the data files.
# Build from the REPO ROOT:  docker build -f deploy/Dockerfile .

# ---- 1. build the admin web app (served by the API at /admin/) ----
FROM node:20-slim AS admin
WORKDIR /src/admin
COPY admin/package.json admin/package-lock.json ./
RUN npm ci --no-audit --no-fund
COPY admin/ ./
RUN npm run build

# ---- 2. the API ----
FROM python:3.11-slim
ENV PYTHONDONTWRITEBYTECODE=1 PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1
WORKDIR /app/backend
COPY backend/pyproject.toml backend/README.md backend/alembic.ini ./
COPY backend/coursedigi_backend ./coursedigi_backend
RUN pip install .

# Data the loader reads on start (taxonomy, curated courses, cities, job-demand exports).
COPY shared/taxonomy /app/shared/taxonomy
COPY shared/curated /app/shared/curated
COPY shared/reference /app/shared/reference
COPY scraper/exports /app/scraper/exports
COPY --from=admin /src/admin/dist /app/admin-ui
COPY deploy/start.sh /app/start.sh

ENV COURSEDIGI_SKILLS_YAML=/app/shared/taxonomy/skills.yaml \
    COURSEDIGI_ROLES_YAML=/app/shared/taxonomy/roles.yaml \
    COURSEDIGI_CITIES_JSON=/app/shared/reference/cities.json \
    COURSEDIGI_CURATED_DIR=/app/shared/curated \
    COURSEDIGI_EXPORTS_DIR=/app/scraper/exports \
    ADMIN_STATIC_DIR=/app/admin-ui \
    PORT=8000

RUN useradd --create-home app && chmod +x /app/start.sh
USER app
EXPOSE 8000
CMD ["/app/start.sh"]
