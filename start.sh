#!/bin/sh
# Migrate and seed (both safe to repeat), then serve.
set -e
python manage.py migrate --no-input
python manage.py bootstrap
exec gunicorn orfias.wsgi:application --bind "0.0.0.0:${PORT:-10000}" \
  --workers "${WEB_CONCURRENCY:-2}" --timeout 60 --access-logfile -
