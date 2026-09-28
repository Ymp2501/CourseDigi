# One container for Render (or any Docker host): the public recommendation API + its data files.
# Database: SQLite inside the container, rebuilt from the data files on every start (nothing to
# keep). Set DATABASE_URL to a MySQL URL instead if you ever want a persistent database.
# The admin area is switched off here (ADMIN_ENABLED=false); it runs on the owner's laptop.
# Build from the REPO ROOT:  docker build -f deploy/Dockerfile .

# ---- the API ----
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
COPY deploy/start.sh /app/start.sh

# Owner decision 2026-09-28: list postings from every source (see scraper/config.yaml exports).
ENV COURSEDIGI_LISTABLE_SOURCES=ncs,schema_org,greenhouse,lever,ashby,parallel_jobs,firecrawl_jobs,naukri,indeed,shine,apna
ENV COURSEDIGI_SKILLS_YAML=/app/shared/taxonomy/skills.yaml \
    COURSEDIGI_ROLES_YAML=/app/shared/taxonomy/roles.yaml \
    COURSEDIGI_CITIES_JSON=/app/shared/reference/cities.json \
    COURSEDIGI_CURATED_DIR=/app/shared/curated \
    COURSEDIGI_EXPORTS_DIR=/app/scraper/exports \
    DATABASE_URL=sqlite:////tmp/coursedigi.db \
    ADMIN_ENABLED=false \
    PORT=8000

RUN useradd --create-home app && chmod +x /app/start.sh
USER app
EXPOSE 8000
CMD ["/app/start.sh"]
