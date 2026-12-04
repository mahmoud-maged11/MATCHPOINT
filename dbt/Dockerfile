FROM python:3.12-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1

WORKDIR /app

COPY dbt/requirements.txt /app/requirements.txt
RUN pip install --no-cache-dir -r /app/requirements.txt

COPY dbt/ /app/dbt/
COPY database/migrations/ /app/migrations/
COPY database/warehouse_bootstrap.py /app/warehouse_bootstrap.py
COPY dbt/profiles.yml.example /root/.dbt/profiles.yml

WORKDIR /app/dbt
CMD ["sh", "-c", "python /app/warehouse_bootstrap.py && dbt seed --profiles-dir /root/.dbt --no-use-colors && dbt run --profiles-dir /root/.dbt --no-use-colors"]
