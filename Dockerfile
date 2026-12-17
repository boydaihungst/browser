FROM debian:trixie-slim

ENV PYTHONUNBUFFERED=1 PIP_NO_CACHE_DIR=1 TINI_SUBREAPER=1

# chromium and its matching driver from Debian (amd64 and arm64). xvfb and xauth
# for the virtual display, python3-tk for PyAutoGUI, tini to reap processes.
# UC Mode patches its own copy of the driver, so "app" must be able to write it.
RUN apt-get update \
    && apt-get install -y --no-install-recommends \
        chromium chromium-driver xvfb xauth python3 python3-venv python3-tk \
        fonts-liberation ca-certificates tini \
    && python3 -m venv /opt/venv \
    && /opt/venv/bin/pip install "seleniumbase==4.60.3" \
    && drivers="$(/opt/venv/bin/python -c 'import seleniumbase, os; print(os.path.dirname(seleniumbase.__file__))')/drivers" \
    && cp /usr/bin/chromedriver "$drivers/uc_driver" \
    && useradd --create-home app \
    && chown -R app:app "$drivers" \
    && rm -rf /var/lib/apt/lists/*

COPY api.py /app/
USER app
EXPOSE 3000

ENTRYPOINT ["/usr/bin/tini", "--"]
CMD ["/opt/venv/bin/python", "/app/api.py"]
