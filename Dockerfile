FROM debian:trixie-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1

# chromium from Debian (amd64 and arm64), Xvfb for a headed browser without a
# screen, python3-tk for PyAutoGUI, tini to reap finished browser processes.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        chromium xvfb python3 python3-venv python3-tk \
        fonts-liberation ca-certificates tini \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install "seleniumbase==4.60.3" \
    && rm -rf /var/lib/apt/lists/* \
    && useradd --create-home app

COPY api.py /app/
USER app
EXPOSE 3000

ENTRYPOINT ["/usr/bin/tini", "-s", "--"]
CMD ["/opt/venv/bin/python", "/app/api.py"]
