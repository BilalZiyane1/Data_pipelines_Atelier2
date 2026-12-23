"""L'ossature du pipeline de préparation : la même pour tous les lots, quelle que soit la source."""
from pipeline.rules import evaluate, load_rules
from pipeline.store import connect, drop_derived
from pipeline.standardize import load_references, standardize
from pipeline.dedup import add_previous, rebuild_clean


READ_BATCH = """
    SELECT _batch_id AS batch_id, _source AS source, series_id, period, value, unit, version,
           _loaded_at AS loaded_at, _ingest_date AS ingest_date
    FROM brut.observations WHERE _batch_id = ? ORDER BY series_id, period
"""
def batches_to_prepare(con):
    """Les lots chargés par l'atelier 1, dans l'ordre où ils sont arrivés."""
    return con.execute("""SELECT batch_id, source FROM brut.ingestion_batches
                          WHERE status = 'chargé' ORDER BY run_date, batch_id""").fetchall()
def prepare_batch(con, batch_id, source, refs, rules):
    rows = con.execute(READ_BATCH, [batch_id]).df()
    rows["row_id"] = range(len(rows))
    df = standardize(rows, refs)                                       # STANDARDISER
    df = add_previous(con, df)                                         # dernière valeur publiée
    violations = evaluate(con, df, rules)                              # CONTRÔLER
    blocking = violations[violations["severity"] == "bloquante"]
    ok = df[~df["row_id"].isin(blocking["row_id"])]                    # pour l'instant, on jette
    con.register("ok", ok)
    con.execute("""INSERT INTO candidates SELECT batch_id, source, series_id, indicator, country, period, value,
                   unit, priority, version, loaded_at FROM ok""")
    con.unregister("ok")
    rebuild_clean(con)
    return {"batch_id": batch_id, "source": source, "rows_in": len(df), "rows_ok": len(ok),
            "rows_quarantined": len(df) - len(ok),
            "warnings": int((violations["severity"] == "avertissement").sum()), "status": "publié", "message": ""}
    
def run():
    """Pour l'instant, chaque lancement jette tout le propre et le recalcule depuis le brut."""
    con = connect()
    drop_derived(con)
    refs, rules = load_references(), load_rules()
    results = [prepare_batch(con, batch_id, source, refs, rules) for batch_id, source in batches_to_prepare(con)]
    con.close()
    return results

