"""Étape 1 : la base propre, avec le brut de l'atelier 1 attaché en lecture seule."""
import tomllib
from pathlib import Path

import duckdb

CONFIG = tomllib.loads(Path("prepare.toml").read_text(encoding="utf-8"))

COLUMNS = """batch_id VARCHAR, source VARCHAR, series_id VARCHAR, indicator VARCHAR, country VARCHAR,
    period DATE, value DOUBLE, unit VARCHAR, priority INTEGER, version INTEGER, loaded_at TIMESTAMP"""

SCHEMA = f"""
CREATE TABLE IF NOT EXISTS candidates ({COLUMNS});
CREATE TABLE IF NOT EXISTS candidates ({COLUMNS});
CREATE TABLE IF NOT EXISTS clean_observations ({COLUMNS});
CREATE TABLE IF NOT EXISTS quarantine (
    batch_id VARCHAR, source VARCHAR, series_id VARCHAR, period DATE, value DOUBLE, unit VARCHAR,
    rule VARCHAR, family VARCHAR, reason VARCHAR, quarantined_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS warnings (
    batch_id VARCHAR, series_id VARCHAR, period DATE, value DOUBLE, rule VARCHAR, family VARCHAR
);
CREATE TABLE IF NOT EXISTS corrections_applied (
    batch_id VARCHAR, series_id VARCHAR, period DATE, old_value DOUBLE, new_value DOUBLE,
    reason VARCHAR, author VARCHAR, applied_at TIMESTAMP
);
CREATE TABLE IF NOT EXISTS staging ({COLUMNS});
CREATE TABLE IF NOT EXISTS prep_batches (
    batch_id VARCHAR PRIMARY KEY, source VARCHAR, rows_in INTEGER, rows_ok INTEGER, rows_quarantined INTEGER,
    warnings INTEGER, reject_rate DOUBLE, status VARCHAR, rules_sha VARCHAR, finished_at TIMESTAMP, message VARCHAR
);
"""

def connect():
    out = Path(CONFIG["output"]["database"])
    out.parent.mkdir(parents=True, exist_ok=True)
    con= duckdb.connect(str(out))
    con.execute(f"ATTACH '{CONFIG['input']['warehouse']}' AS brut (READ_ONLY)")
    con.execute(SCHEMA)
    return con

def drop_derived(con):
    """Tout ce qui est propre se jette et se recalcule ; le brut, lui, ne bouge pas."""
    for(table,) in con.execute("SELECT table_name FROM duckdb_tables() WHERE database_name = current_database()").fetchall():
        con.execute(f"DROP TABLE {table}")
    con.execute(SCHEMA)