# MATCHPOINT Airflow image: official Airflow 3.3.2 plus an ISOLATED virtualenv for the collectors.
# The collectors' pinned dependencies live in /opt/collectors-venv so they can never conflict with
# Airflow's own constraints. The repo code is copied in (reproducible image, no bind-mounted code).
FROM apache/airflow:3.3.2-python3.12

ENV COLLECTORS_PYTHON=/opt/collectors-venv/bin/python \
    PLAYWRIGHT_BROWSERS_PATH=/opt/playwright

USER root
RUN mkdir -p /opt/matchpoint /opt/collectors-venv /opt/airflow/snapshots /opt/airflow/locks /opt/airflow/localappdata \
    && chown -R airflow:0 /opt/matchpoint /opt/collectors-venv /opt/airflow/snapshots /opt/airflow/locks /opt/airflow/localappdata
USER airflow

RUN python -c "import sys; assert sys.version_info[:2] == (3, 12), sys.version"

COPY --chown=airflow:0 scrapers/requirements.txt /tmp/collectors-requirements.txt
RUN python -m venv /opt/collectors-venv \
    && /opt/collectors-venv/bin/python -m pip install --no-cache-dir -r /tmp/collectors-requirements.txt \
    && /opt/collectors-venv/bin/python -m pip check

USER root
RUN apt-get update \
    && apt-get install -y --no-install-recommends libatomic1 \
    && mkdir -p /opt/playwright \
    && chown -R airflow:0 /opt/playwright \
    && /opt/collectors-venv/bin/playwright install-deps chromium \
    && rm -rf /var/lib/apt/lists/*
USER airflow
RUN /opt/collectors-venv/bin/playwright install chromium

COPY --chown=airflow:0 scrapers /opt/matchpoint/scrapers
COPY --chown=airflow:0 config /opt/matchpoint/config
COPY --chown=airflow:0 database /opt/matchpoint/database
