# syntax=docker/dockerfile:1.7

ARG PYTHON_VERSION=3.11-slim

FROM python:${PYTHON_VERSION} AS builder

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    VENV_PATH=/opt/venv

WORKDIR /build

RUN python -m venv "${VENV_PATH}"
ENV PATH="${VENV_PATH}/bin:${PATH}"

COPY requirements.txt ./
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install --upgrade pip setuptools wheel && \
    pip wheel --wheel-dir /build/wheels -r requirements.txt


# Optional CI/CD target:
# docker build --target security-scan -f docker/Dockerfile .
FROM builder AS security-scan
RUN --mount=type=cache,target=/root/.cache/pip \
    pip install pip-audit && \
    pip-audit --progress-spinner off --requirement requirements.txt


FROM python:${PYTHON_VERSION} AS runtime

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1 \
    PIP_NO_CACHE_DIR=1 \
    VENV_PATH=/opt/venv \
    PATH="/opt/venv/bin:${PATH}" \
    APP_MODULE="app.main:app" \
    APP_PORT="8000"

WORKDIR /app

RUN groupadd --system app && \
    useradd --system --gid app --create-home --home-dir /home/app app

COPY requirements.txt /tmp/requirements.txt
COPY --from=builder /build/wheels /tmp/wheels
RUN python -m venv "${VENV_PATH}" && \
    pip install --no-index --find-links=/tmp/wheels -r /tmp/requirements.txt && \
    rm -rf /tmp/wheels /tmp/requirements.txt

COPY --chown=app:app . /app

USER app

EXPOSE 8000

HEALTHCHECK --interval=30s --timeout=5s --start-period=20s --retries=3 \
  CMD python -c "import os,sys,urllib.request;port=os.getenv('APP_PORT','8000');url=f'http://127.0.0.1:{port}/health';sys.exit(0 if urllib.request.urlopen(url, timeout=3).status == 200 else 1)"

CMD ["sh", "-c", "uvicorn ${APP_MODULE} --host 0.0.0.0 --port ${APP_PORT}"]
