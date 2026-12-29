# Render detects this file and uses the Docker runtime.
FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
WORKDIR /app
RUN pip install --no-cache-dir uv==0.11.32
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY . .
# A throwaway key: collectstatic only needs settings to load.
RUN SECRET_KEY=build-only python manage.py collectstatic --no-input
RUN useradd --system app
USER app
CMD ["sh", "start.sh"]
