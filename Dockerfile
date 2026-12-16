FROM python:3.11-alpine@sha256:59604d75b47cfb5aa59c56705a74c886877b09a68f9f2b3e16e7b95a0d504a5d

ARG APP_VERSION=0.1.0
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    APP_VERSION=${APP_VERSION}

WORKDIR /srv/calculator
COPY requirements.txt .
# Keep Python package installation at build time and remove the package tools
# before creating the final runtime image.
RUN apk upgrade --no-cache --available \
    && python -m pip --isolated install --no-cache-dir --only-binary=:all: -r requirements.txt \
    && python -m pip check \
    && python -m pip uninstall -y pip setuptools wheel \
    && addgroup -S -g 10001 calculator \
    && adduser -S -D -H -u 10001 -G calculator calculator \
    && rm -rf /var/cache/apk/*

# Runtime user needs read access only. Keep source files owned by root.
COPY app/ ./app/
COPY VERSION .
USER 10001:10001
EXPOSE 8000
HEALTHCHECK --interval=15s --timeout=3s --start-period=5s --retries=3 \
    CMD ["python", "-c", "from urllib.request import urlopen; urlopen('http://127.0.0.1:8000/health', timeout=2).close()"]
CMD ["python", "-m", "uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--no-proxy-headers"]
