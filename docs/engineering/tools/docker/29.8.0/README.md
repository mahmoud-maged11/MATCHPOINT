# Docker CLI 29.8.0

Verified on 2026-12-04. The Collector tests use the existing `matchpoint-phase2-airflow:runtime-v3` image with `/opt/collectors-venv/bin/python`, current `scrapers` and `tests` source mounted read-only, `--network none`, read-only root, temporary `/tmp`, and no credentials or production volumes. Version verification does not include Docker daemon internals. Do not retain raw Docker inspection output.
