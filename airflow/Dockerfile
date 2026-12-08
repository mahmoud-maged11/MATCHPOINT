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
    && /opt/collectors-venv/bin/python -m pip check \
    && /opt/collectors-venv/bin/python -c "import psycopg, psycopg2"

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
COPY --chown=airflow:0 matchpoint_process_tree.py /opt/matchpoint/matchpoint_process_tree.py
COPY --chown=airflow:0 database /opt/matchpoint/database

# Independent downstream environments.
USER root
RUN mkdir -p /opt/dbt-venv /opt/loader-venv \
    && chown -R airflow:0 /opt/dbt-venv /opt/loader-venv

USER airflow

COPY --chown=airflow:0 dbt/requirements.txt /tmp/dbt-requirements.txt
COPY --chown=airflow:0 clickhouse_loader/requirements.txt /tmp/loader-requirements.txt

RUN python -m venv /opt/dbt-venv \
    && /opt/dbt-venv/bin/python -m pip install --no-cache-dir -r /tmp/dbt-requirements.txt \
    && /opt/dbt-venv/bin/python -m pip check

RUN python -m venv /opt/loader-venv \
    && /opt/loader-venv/bin/python -m pip install --no-cache-dir -r /tmp/loader-requirements.txt \
    && /opt/loader-venv/bin/python -m pip check

ENV MATCHPOINT_DBT_PYTHON=/opt/dbt-venv/bin/python \
    MATCHPOINT_LOADER_PYTHON=/opt/loader-venv/bin/python

RUN /opt/dbt-venv/bin/dbt --version \
    && /opt/dbt-venv/bin/python -c "import dbt, psycopg2" \
    && /opt/loader-venv/bin/python -c "import clickhouse_connect, psycopg2, dotenv"

ENV PYTHONPATH="/opt/matchpoint:/opt/airflow/dags"

# MATCHPOINT accepted downstream runtime
COPY --chown=airflow:0 dbt/ /opt/matchpoint/dbt/
COPY --chown=airflow:0 dbt/profiles.yml.example /opt/matchpoint/dbt/profiles.yml
COPY --chown=airflow:0 clickhouse_loader/ /opt/matchpoint/clickhouse_loader/
COPY --chown=airflow:0 clickhouse/contracts/powerbi_views.json /opt/matchpoint/clickhouse/contracts/powerbi_views.json

ENV MATCHPOINT_REPO_ROOT=/opt/matchpoint
ENV MATCHPOINT_DBT_PROFILES=/opt/matchpoint/dbt

# Package DAGs with the same runtime source revision.
COPY --chown=root:0 airflow/dags/ /opt/airflow/dags/

# Record the verified source revision and packaged file inventory.
ARG MATCHPOINT_BUILD_GIT_SHA
USER root
COPY --chown=root:0 airflow/build_runtime_provenance.py /tmp/build_runtime_provenance.py
RUN python /tmp/build_runtime_provenance.py "${MATCHPOINT_BUILD_GIT_SHA}" \
    && chown root:0 /opt/matchpoint/runtime-provenance.json \
    && chmod 0444 /opt/matchpoint/runtime-provenance.json \
    && rm /tmp/build_runtime_provenance.py

# Runtime source protection
RUN chown -R root:0 /opt/matchpoint /opt/airflow/dags \
    && chmod -R a-w /opt/matchpoint /opt/airflow/dags \
    && mkdir -p /opt/matchpoint/dbt/target /opt/matchpoint/dbt/logs \
    && chown -R airflow:0 /opt/matchpoint/dbt/target /opt/matchpoint/dbt/logs \
    && chmod 0770 /opt/matchpoint/dbt/target /opt/matchpoint/dbt/logs

LABEL org.opencontainers.image.revision="${MATCHPOINT_BUILD_GIT_SHA}"
ENV MATCHPOINT_GIT_SHA="${MATCHPOINT_BUILD_GIT_SHA}"
ENV MATCHPOINT_PACKAGED_RUNTIME=1
USER airflow
