import csv
from pathlib import Path
from matchpoint_ingestion import registry, gate
from downstream_orchestration import REQUIRED_COLLECTION_UNITS, ACTIVE_OPERATIONAL_CONTRACT_VERSION
import pytest

ROOT = Path(__file__).resolve().parents[2]

def test_collection_pause_keeps_historical_analytical_eligibility():
    rows = {r['source_name']: r for r in csv.DictReader((ROOT/'dbt/seeds/supported_sources.csv').open())}
    assert rows['itida']['is_active_collection'] == 'false'
    assert rows['itida']['is_current_opportunity_eligible'] == 'true'
    assert rows['itida']['is_analytics_eligible'] == 'true'
    assert 'itida' not in registry.SOURCES
    assert len(registry.all_units()) == 5
    assert ('itida', 'default') not in REQUIRED_COLLECTION_UNITS
    assert ACTIVE_OPERATIONAL_CONTRACT_VERSION == 'matchpoint-operational-v4'
    with pytest.raises(gate.GateClosed):
        gate.selected_units({'sources':['itida'], 'endpoints':[]})

def test_serving_metadata_keeps_independent_source_flags():
    for path in ['dbt/models/gold/dimensions/dim_sources.sql', 'dbt/models/gold/marts/mart_opportunities_by_source.sql']:
        text=(ROOT/path).read_text()
        assert 'is_active_collection' in text and 'is_analytics_eligible' in text
        assert 'WHERE is_active_collection' not in text
    fact=(ROOT/'dbt/models/gold/facts/fct_opportunities.sql').read_text()
    assert 'is_analytics_eligible' in fact and 'is_current_opportunity_eligible' in fact
    assert 'is_active_collection' not in fact

def test_sql_v4_keeps_strict_completion_and_retains_v3():
    text=(ROOT/'database/migrations/014_itida_temporary_collection_pause.sql').read_text()
    assert "r.status = 'completed'" in text
    assert "interval '72 hours'" in text
    assert "r.contract_version = '3.0.0'" in text
    assert "('itida', 'default')" not in text
    assert 'verify_operational_runs_v4' in text
    assert 'DROP ' not in text and 'UPDATE bronze.' not in text
    assert (ROOT/'database/migrations/013_forasna_collection_retirement.sql').exists()
