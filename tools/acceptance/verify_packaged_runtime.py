"""Verify the packaged MATCHPOINT runtime manifest without printing its SHA."""

import json
import sys
from pathlib import Path


REPO_ROOT = Path("/opt/matchpoint")
DAG_ROOT = Path("/opt/airflow/dags")
sys.path.insert(0, str(DAG_ROOT))

import downstream_orchestration


manifest = json.loads(
    (REPO_ROOT / "runtime-provenance.json").read_text(encoding="utf-8")
)
verified = downstream_orchestration.verify_packaged_provenance(
    REPO_ROOT,
    manifest["git_sha"],
)
if verified != manifest["git_sha"]:
    raise SystemExit("PACKAGED_PROVENANCE=FAILED")

print("PACKAGED_PROVENANCE=PASSED")
