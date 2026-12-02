# MATCHPOINT Airflow image: official Airflow 3.3.2 plus an ISOLATED virtualenv for the collectors.
# The collectors' pinned dependencies live in /opt/collectors-venv so they can never conflict with
# Airflow's own constraints. The repo code is copied in (reproducible image, no bind-mounted code).
FROM apache/airflow:3.3.2

USER root
RUN mkdir -p /opt/matchpoint /opt/collectors-venv /opt/airflow/snapshots /opt/airflow/locks /opt/airflow/localappdata \
    && chown -R airflow:0 /opt/matchpoint /opt/collectors-venv /opt/airflow/snapshots /opt/airflow/locks /opt/airflow/localappdata
USER airflow

COPY --chown=airflow:0 scrapers/requirements.txt /tmp/collectors-requirements.txt
RUN python -m venv /opt/collectors-venv \
    && /opt/collectors-venv/bin/pip install --no-cache-dir --upgrade pip \
    && /opt/collectors-venv/bin/pip install --no-cache-dir -r /tmp/collectors-requirements.txt

COPY --chown=airflow:0 scrapers /opt/matchpoint/scrapers
COPY --chown=airflow:0 config /opt/matchpoint/config
COPY --chown=airflow:0 database /opt/matchpoint/database