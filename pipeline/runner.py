"""L'ossature du pipeline de préparation : la même pour tous les lots, quelle que soit la source."""
import hashlib
from pathlib import Path

from pipeline import publish as wap
from pipeline.dedup import add_previous
from pipeline.quarantine import apply_corrections, isolate
from pipeline.rules import evaluate, load_rules
from pipeline.standardize import load_references, standardize
from pipeline.store import connect, drop_derived


READ_BATCH = """
    SELECT _batch_id AS batch_id, _source AS source, series_id, period, value, unit, version,
           _loaded_at AS loaded_at, _ingest_date AS ingest_date
    FROM brut.observations WHERE _batch_id = ? ORDER BY series_id, period
"""
AGE = "SELECT max(_ingest_date) - max(period) FROM brut.observations WHERE _batch_id = ?"

def batches_to_prepare(con, mode):
    """Les lots chargés par l'atelier 1, dans l'ordre où ils sont arrivés."""
    where = {"pending": "batch_id NOT IN (SELECT batch_id FROM prep_batches WHERE status = 'publié')",
             "quarantine": "batch_id IN (SELECT batch_id FROM quarantine)",
             "all": "true"}[mode]
    return con.execute(f"""SELECT batch_id, source FROM brut.ingestion_batches
                           WHERE status = 'chargé' AND {where}
                             AND EXISTS (SELECT 1 FROM brut.observations o
                                         WHERE o._batch_id = ingestion_batches.batch_id)
                           ORDER BY run_date, batch_id""").fetchall()
def rules_fingerprint():
    """L'empreinte des règles et des référentiels : on sait avec quelle version chaque lot a été préparé."""
    files = sorted(Path("reference").glob("*.csv")) + [Path("rules.toml")]
    return hashlib.sha256(b"".join(f.read_bytes() for f in files)).hexdigest()[:12]
def prepare_batch(con, batch_id, source, refs, rules):
    rows = con.execute(READ_BATCH, [batch_id]).df()
    rows["row_id"] = range(len(rows))
    rows = apply_corrections(con, rows, batch_id)                     # corrections déclarées
    df = add_previous(con, standardize(rows, refs))                    # 1. STANDARDISER
    violations = evaluate(con, df, rules)                              # 2. CONTRÔLER
    ok, n_quarantined, n_warnings = isolate(con, df, violations, batch_id)   # 3. ISOLER
    wap.write_staging(con, ok, batch_id)                               # 4. ÉCRIRE
    age = con.execute(AGE, [batch_id]).fetchone()[0]                   # fraîcheur du lot, en jours
    rate, problems = wap.audit(con, source, len(df), n_quarantined, age)   # 5. AUDITER
    if not problems:
        wap.publish(con, batch_id)                                     # 6. PUBLIER
    result = {"batch_id": batch_id, "source": source, "rows_in": len(df), "rows_ok": len(ok),
              "rows_quarantined": n_quarantined, "warnings": n_warnings, "reject_rate": rate,
              "status": "retenu" if problems else "publié", "rules_sha": rules_fingerprint(),
              "message": " ; ".join(problems)}
    wap.register(con, result)
    return result    
   
def run(mode="pending", batch=None):
    con = connect()
    if mode == "all":
        drop_derived(con)
    refs, rules = load_references(), load_rules()
    todo = [(batch, batch.split("-")[0])] if batch else batches_to_prepare(con, mode)
    results = [prepare_batch(con, batch_id, source, refs, rules) for batch_id, source in todo]
    con.close()
    return results
