FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS builder

ARG UV_VERSION=0.12.7
ARG APP_VERSION=0.1.0
ARG SOURCE_REVISION=0000000000000000000000000000000000000000
ARG BUILT_AT=1970-01-01T00:00:00Z
ARG SUPPORTED_MIGRATION_HEAD=f000_0001

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build

RUN python -m pip install --no-cache-dir --disable-pip-version-check "uv==${UV_VERSION}"

COPY pyproject.toml uv.lock ./
RUN uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY alembic.ini ./
COPY migrations ./migrations
RUN uv sync --frozen --no-dev --no-editable

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS runtime

ARG APP_UID=10001
ARG APP_GID=10001
ARG APP_VERSION=0.1.0
ARG SOURCE_REVISION=0000000000000000000000000000000000000000
ARG BUILT_AT=1970-01-01T00:00:00Z
ARG SUPPORTED_MIGRATION_HEAD=f000_0001

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_PLATFORM_APP_VERSION="${APP_VERSION}" \
    DATA_PLATFORM_SOURCE_REVISION="${SOURCE_REVISION}" \
    DATA_PLATFORM_BUILT_AT="${BUILT_AT}" \
    DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS="${SUPPORTED_MIGRATION_HEAD}"

LABEL org.opencontainers.image.title="KLTN Data Platform" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.created="${BUILT_AT}" \
      io.kltn.data-platform.migration-head="${SUPPORTED_MIGRATION_HEAD}"

RUN groupadd --gid "${APP_GID}" app \
    && useradd --uid "${APP_UID}" --gid app --create-home --shell /usr/sbin/nologin app

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder --chown=app:app /build/alembic.ini /app/alembic.ini
COPY --from=builder --chown=app:app /build/migrations /app/migrations

USER app

# Compose selects either "api" or "worker" as the command for this one immutable image.
ENTRYPOINT ["python", "-m", "data_platform.bootstrap"]
CMD ["api"]
