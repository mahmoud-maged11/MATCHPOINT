import importlib
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

modules = (
    "psycopg2",
    "pycountry",
    "pydantic",
    "scrapers.models",
    "scrapers.storage.bronze",
    "database.warehouse_bootstrap",
    "tools.ws01p00_pg_acceptance",
)
for name in modules:
    importlib.import_module(name)
print(f"import_smoke=passed; modules={len(modules)}")
