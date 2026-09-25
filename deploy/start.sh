#!/bin/sh
# Container start: create tables -> load the data files (incl. shared/curated/admin_overrides.yaml) -> serve.
set -e
coursedigi-backend db upgrade
coursedigi-backend load all
# --proxy-headers: Render terminates HTTPS in front of us (correct client IPs in logs).
exec uvicorn coursedigi_backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" \
     --proxy-headers --forwarded-allow-ips='*'
