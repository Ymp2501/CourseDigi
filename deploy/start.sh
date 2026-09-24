#!/bin/sh
# Container start: migrate -> (re)load data (idempotent; admin course edits are re-applied) ->
# create the first admin if ADMIN_BOOTSTRAP_* is set -> serve.
set -e
coursedigi-backend db upgrade
coursedigi-backend load all
coursedigi-backend admin bootstrap
# --proxy-headers: Render terminates HTTPS in front of us; needed for the admin per-IP login limiter.
exec uvicorn coursedigi_backend.main:app --host 0.0.0.0 --port "${PORT:-8000}" \
     --proxy-headers --forwarded-allow-ips='*'
