import hashlib
import json
import re
import sys
from pathlib import Path

repo = Path("/opt/matchpoint")
revision = sys.argv[1]

if not re.fullmatch(r"[0-9a-f]{40}", revision):
    raise SystemExit("Invalid build Git revision")

roots = (
    repo / "scrapers",
    repo / "database",
    repo / "dbt",
    repo / "clickhouse_loader",
    repo / "clickhouse" / "contracts",
    Path("/opt/airflow/dags"),
)

excluded = {
    "__pycache__", "target", "logs",
    ".pytest_cache", "dbt_packages",
}

paths = {repo / "matchpoint_process_tree.py"}

for root in roots:
    if not root.is_dir():
        raise SystemExit("Required runtime directory missing")

    for path in root.rglob("*"):
        if not path.is_file():
            continue

        if excluded.intersection(path.relative_to(root).parts):
            continue

        if path.suffix == ".pyc":
            continue

        if path.is_symlink():
            raise SystemExit("Unexpected runtime symlink")

        paths.add(path.resolve())

manifest = {
    "git_sha": revision,
    "files": {
        str(path): hashlib.sha256(path.read_bytes()).hexdigest()
        for path in sorted(paths)
    },
}

destination = repo / "runtime-provenance.json"

destination.write_text(
    json.dumps(manifest, indent=2, sort_keys=True) + "\n",
    encoding="utf-8",
)

print(f"RUNTIME_MANIFEST_FILES={len(paths)}")