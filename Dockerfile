# TeamPaste in a container: the same standard-library server, nothing installed, no build step
# (the interface bundle web/static/app.js is committed). Start it with: docker compose up -d
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    TEAMPASTE_DIR=/data

# Unprivileged user; the shared data lives in /data, readable by the service only.
RUN useradd --system --uid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin teampaste \
    && install -d -o teampaste -m 700 /data

WORKDIR /opt/teampaste
COPY teampaste/ teampaste/
COPY locales/ locales/
COPY web/ web/
COPY LICENSE THIRD_PARTY_NOTICES.md ./

USER teampaste
VOLUME /data
EXPOSE 789

# A static file passes every check without a browser pass; follows TEAMPASTE_PORT and HTTPS.
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD ["python3", "-c", "\
import os, ssl, urllib.request; \
scheme = 'https' if os.environ.get('TEAMPASTE_TLS_CERT') else 'http'; \
port = os.environ.get('TEAMPASTE_PORT', '789'); \
urllib.request.urlopen(f'{scheme}://127.0.0.1:{port}/static/app.js', timeout=4, \
context=ssl._create_unverified_context())"]

# Python stops at once on SIGINT; as process 1 it would ignore SIGTERM.
STOPSIGNAL SIGINT
CMD ["python3", "-m", "teampaste"]
