# Docker Runtime Notes

Docker CLI 29.8.0 is verified on 2026-12-04. Use the existing runtime image for isolated tests; bypass its Airflow entrypoint when directly invoking a component interpreter. Use `--network none`, read-only source mounts, and no production volumes or environment files for fixture tests. See the version-specific record for the current Collector invocation.
