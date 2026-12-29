# Render detects this file and uses the Docker runtime.
# Lighter photos. Its own stage, so it is cached until the storefront changes
FROM python:3.14-slim AS images
RUN pip install --no-cache-dir pillow==13.0.0
COPY optimize_images.py /
COPY frontend /frontend
RUN python /optimize_images.py /frontend

# The code without the original photos, so they never reach the final image
FROM python:3.14-slim AS code
COPY . /src
RUN rm -rf /src/frontend

FROM python:3.14-slim
ENV PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 UV_PYTHON_DOWNLOADS=never PATH="/app/.venv/bin:$PATH"
WORKDIR /app
RUN pip install --no-cache-dir uv==0.11.32
COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project
COPY --from=code /src .
COPY --from=images /frontend ./frontend
# A throwaway key: collectstatic only needs settings to load.
RUN SECRET_KEY=build-only python manage.py collectstatic --no-input
RUN useradd --system app
USER app
CMD ["sh", "start.sh"]
