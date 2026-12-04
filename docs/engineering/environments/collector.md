# Collector Runtime

- Purpose: source scraping, CLI routing, ingestion persistence and checkpoint work.
- Verified environment: `matchpoint-phase2-airflow:runtime-v3`, `/opt/collectors-venv/bin/python` (Python 3.12.14), pytest 9.2.0. The current worktree was mounted read-only and its source hashes were checked in the container before test execution.
- Manifest: `scrapers/requirements.txt`.
- Source mount: use the current worktree as a read-only bind mount in disposable tests; never rely on image-copied source for validation.
- Configuration: injected only into the Collector runtime. Do not print or copy values into documentation.
- Isolation: do not use Loader or host Python for collector tests; do not grant Collector access to Gold or application schemas.
- Reproducible fixture testing: PowerShell argument array to `docker run --rm --network none --read-only --tmpfs /tmp:rw,noexec,nosuid,size=128m --mount type=bind,source=<worktree>,target=/workspace,readonly --workdir /workspace --env MATCHPOINT_LOCK_DIR=/tmp/matchpoint-locks --entrypoint /opt/collectors-venv/bin/python matchpoint-phase2-airflow:runtime-v3 -m pytest -q -p no:cacheprovider tests/test_collection_cli.py tests/test_source_config.py tests/test_local_source_lock.py tests/test_rejection_policy.py`. The verified result was 103 passed, 16 skipped, 0 failed. The skips are PostgreSQL integration tests guarded by the existing opt-in flag.
- Do not treat read-only filesystem errors from the default user state directory as application failures: fixture runs must point `MATCHPOINT_LOCK_DIR` at the disposable `/tmp` mount.
