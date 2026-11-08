FROM ghcr.io/astral-sh/uv:0.12.7@sha256:95f2aa1fe59274951cfe9b0cbc7972e879ff1004bc8945d130a32eb0dbd85945 AS uv

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS builder

ARG APP_VERSION=0.1.0
ARG SOURCE_REVISION=0000000000000000000000000000000000000000
ARG BUILT_AT=1970-01-01T00:00:00Z
ARG SUPPORTED_MIGRATION_HEADS=f000_0001,l1m03_0002,l2m08_0001

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    UV_LINK_MODE=copy \
    UV_PROJECT_ENVIRONMENT=/opt/venv

WORKDIR /build

COPY --from=uv /uv /uvx /bin/

COPY pyproject.toml uv.lock ./
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-install-project

COPY src ./src
COPY alembic.ini alembic-layer1.ini ./
COPY migrations ./migrations
RUN --mount=type=cache,target=/root/.cache/uv \
    uv sync --frozen --no-dev --no-editable

FROM python:3.12.11-slim-bookworm@sha256:519591d6871b7bc437060736b9f7456b8731f1499a57e22e6c285135ae657bf7 AS runtime

ARG APP_UID=10001
ARG APP_GID=10001
ARG APP_VERSION=0.1.0
ARG SOURCE_REVISION=0000000000000000000000000000000000000000
ARG BUILT_AT=1970-01-01T00:00:00Z
ARG SUPPORTED_MIGRATION_HEADS=f000_0001,l1m03_0002,l2m08_0001

ENV PATH="/opt/venv/bin:${PATH}" \
    PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    DATA_PLATFORM_APP_VERSION="${APP_VERSION}" \
    DATA_PLATFORM_SOURCE_REVISION="${SOURCE_REVISION}" \
    DATA_PLATFORM_BUILT_AT="${BUILT_AT}" \
    DATA_PLATFORM_SUPPORTED_MIGRATION_HEADS="${SUPPORTED_MIGRATION_HEADS}"

LABEL org.opencontainers.image.title="KLTN Data Platform" \
      org.opencontainers.image.version="${APP_VERSION}" \
      org.opencontainers.image.revision="${SOURCE_REVISION}" \
      org.opencontainers.image.created="${BUILT_AT}" \
      io.kltn.data-platform.migration-heads="${SUPPORTED_MIGRATION_HEADS}"

RUN groupadd --gid "${APP_GID}" app \
    && useradd --uid "${APP_UID}" --gid app --create-home --shell /usr/sbin/nologin app \
    && mkdir -p /var/lib/data-platform/credentials \
    && chown -R app:app /var/lib/data-platform

WORKDIR /app

COPY --from=builder /opt/venv /opt/venv
COPY --from=builder --chown=app:app /build/alembic.ini /app/alembic.ini
COPY --from=builder --chown=app:app /build/alembic-layer1.ini /app/alembic-layer1.ini
COPY --from=builder --chown=app:app /build/migrations /app/migrations

USER app

# Compose selects either "api" or "worker" as the command for this one immutable image.
ENTRYPOINT ["python", "-m", "data_platform.bootstrap"]
CMD ["api"]
