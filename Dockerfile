# Relais in a container: the same standard-library server, nothing installed, no build step
# (the interface bundle web/static/app.js is committed). Start it with: docker compose up -d
FROM python:3.15-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    RELAIS_DIR=/data

# Unprivileged user; the shared data lives in /data, readable by the service only.
RUN useradd --system --uid 10001 --no-create-home --home-dir /nonexistent --shell /usr/sbin/nologin relais \
    && install -d -o relais -m 700 /data

WORKDIR /opt/relais
COPY relais/ relais/
COPY locales/ locales/
COPY web/ web/

USER relais
VOLUME /data
EXPOSE 789

# A static file passes every check without a browser pass; follows RELAIS_PORT and HTTPS.
HEALTHCHECK --interval=30s --timeout=5s --start-period=5s --retries=3 CMD ["python3", "-c", "\
import os, ssl, urllib.request; \
scheme = 'https' if os.environ.get('RELAIS_TLS_CERT') else 'http'; \
port = os.environ.get('RELAIS_PORT', '789'); \
urllib.request.urlopen(f'{scheme}://127.0.0.1:{port}/static/app.js', timeout=4, \
context=ssl._create_unverified_context())"]

# Python stops at once on SIGINT; as process 1 it would ignore SIGTERM.
STOPSIGNAL SIGINT
CMD ["python3", "-m", "relais"]
