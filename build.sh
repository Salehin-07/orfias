#!/usr/bin/env bash
set -o errexit
uv sync --frozen --no-dev
uv run --no-sync manage.py collectstatic --no-input
uv run --no-sync manage.py migrate --no-input
uv run --no-sync manage.py bootstrap
