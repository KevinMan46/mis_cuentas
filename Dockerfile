FROM ghcr.io/astral-sh/uv:0.13.10@sha256:a3ea1357342c1a4bf9a0c53a3deb1b55379aefa037338d8113d5771efa01774f AS uv
FROM python:3.16.0a2-slim@sha256:62de2628c6fb67671f1c6753e2227b2d65f0eef87bb59f14e09257acd44390c6 AS python-base

FROM python-base AS build
COPY --from=uv /uv /usr/local/bin/uv
ENV UV_PYTHON_DOWNLOADS=never UV_LINK_MODE=copy
WORKDIR /srv
COPY pyproject.toml uv.lock .python-version ./
ARG INSTALL_OPTIONAL=false
ARG INSTALL_EXTRAS=
ARG REQUIRED_EXTRA=
RUN set --; \
    if [ "$INSTALL_OPTIONAL" = "true" ] && [ -n "$INSTALL_EXTRAS" ]; then \
        echo "Choose INSTALL_OPTIONAL=true or INSTALL_EXTRAS, not both" >&2; exit 2; \
    elif [ "$INSTALL_OPTIONAL" = "true" ]; then \
        set -- --all-extras; \
    elif [ -n "$INSTALL_EXTRAS" ]; then \
        remaining="$INSTALL_EXTRAS"; \
        while :; do \
            extra=${remaining%%,*}; \
            set -- "$@" --extra "$extra"; \
            [ "$remaining" != "$extra" ] || break; \
            remaining=${remaining#*,}; \
        done; \
    fi; \
    if [ "$INSTALL_OPTIONAL" != "true" ] && [ -n "$REQUIRED_EXTRA" ]; then \
        set -- "$@" --extra "$REQUIRED_EXTRA"; \
    fi; \
    uv sync --locked --no-default-groups "$@"

FROM python-base
ENV PATH="/srv/.venv/bin:$PATH" PYTHONUNBUFFERED=1 PYTHONDONTWRITEBYTECODE=1 APP_HOST=0.0.0.0
WORKDIR /srv
# Apply available Debian fixes and remove package installers from the runtime.
RUN apt-get update \
    && apt-get install -y --no-install-recommends --only-upgrade \
        libc-bin=2.41-12+deb13u6 libc6=2.41-12+deb13u6 \
        libssl3t64=3.5.10-1~deb13u1 openssl=3.5.10-1~deb13u1 \
        openssl-provider-legacy=3.5.10-1~deb13u1 libzstd1=1.5.7+dfsg-1+deb13u1 \
    && rm -rf /var/lib/apt/lists/* \
    && /usr/local/bin/python -m pip uninstall --yes pip \
    && /usr/local/bin/python -c 'import shutil, sysconfig; from pathlib import Path; shutil.rmtree(Path(sysconfig.get_path("stdlib")) / "ensurepip")'
RUN groupadd --gid 10001 backend && useradd --uid 10001 --gid 10001 --no-create-home backend
COPY --from=build /srv/.venv /srv/.venv
COPY app app
COPY migrations migrations
COPY alembic.ini .
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=10s --timeout=4s --start-period=10s CMD ["python", "-c", "import os; from urllib.request import urlopen; urlopen('http://localhost:'+os.environ.get('APP_PORT','8000')+'/health/live',timeout=3).close()"]
CMD ["python", "-m", "app"]
