"""Étape 7 : écrire en zone d'attente, auditer le lot, ne publier qu'au-dessus du seuil."""
from pipeline.dedup import rebuild_clean
from pipeline.store import CONFIG

COLUMNS = "batch_id, source, series_id, indicator, country, period, value, unit, priority, version, loaded_at"


def write_staging(con, ok, batch_id):
    con.execute("DELETE FROM staging WHERE batch_id = ?", [batch_id])
    con.register("ok", ok)
    con.execute(f"INSERT INTO staging SELECT {COLUMNS} FROM ok")
    con.unregister("ok")

def audit(con, source, rows_in, rows_quarantined, age_days):
    """Les contrôles du lot entier : part de lignes en quarantaine, volume, fraîcheur."""
    rules = CONFIG["publication"]
    problems = []
    rate = rows_quarantined / rows_in if rows_in else 0.0
    if rate > rules["max_reject_rate"]:
        problems.append(f"{rate:.0%} des lignes en quarantaine, le seuil est {rules['max_reject_rate']:.0%}")
    usual = con.execute("SELECT median(rows_in) FROM prep_batches WHERE source = ? AND status = 'publié'",
                        [source]).fetchall()[0][0]
    if usual and rows_in < rules["min_volume_ratio"] * usual:
        problems.append(f"volume trop faible : {rows_in} lignes, {usual:.0f} d'habitude")
    if usual and rows_in > rules["max_volume_ratio"] * usual:
        problems.append(f"volume trop élevé : {rows_in} lignes, {usual:.0f} d'habitude")
    max_age = rules["max_age_days"].get(source)
    if max_age is not None and age_days > max_age:
        problems.append(f"lot périmé : données vieilles de {age_days} jours, {max_age} au plus")
    return rate, problems

def publish(con, batch_id):
    """Tout ou rien : les candidates du lot remplacent les anciennes, puis la table propre est recalculée."""
    con.execute("BEGIN TRANSACTION")
    try:
        con.execute("DELETE FROM candidates WHERE batch_id = ?", [batch_id])
        con.execute("INSERT INTO candidates SELECT * FROM staging WHERE batch_id = ?", [batch_id])
        con.execute("DELETE FROM staging WHERE batch_id = ?", [batch_id])
        rebuild_clean(con)
        con.execute("COMMIT")
    except Exception:
        con.execute("ROLLBACK")
        raise

def register(con, r):
    con.execute("INSERT OR REPLACE INTO prep_batches VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, current_timestamp, ?)",
                [r["batch_id"], r["source"], r["rows_in"], r["rows_ok"], r["rows_quarantined"], r["warnings"],
                 r["reject_rate"], r["status"], r["rules_sha"], r["message"]])
