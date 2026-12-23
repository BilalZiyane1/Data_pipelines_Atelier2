"""Étape 6 : on met de côté plutôt que supprimer ; on corrige par déclaration, et on le journalise."""
from pathlib import Path

import pandas as pd

CORRECTIONS = Path("reference") / "corrections.csv"


def isolate(con, df, violations, batch_id):
    """Les lignes qui violent une règle bloquante partent en quarantaine, avec leur motif."""
    con.execute("DELETE FROM quarantine WHERE batch_id = ?", [batch_id])
    con.execute("DELETE FROM warnings WHERE batch_id = ?", [batch_id])
    blocking = violations[violations["severity"] == "bloquante"].drop_duplicates("row_id")
    warned = violations[(violations["severity"] == "avertissement") & ~violations["row_id"].isin(blocking["row_id"])]
    con.register("q", df.merge(blocking, on="row_id"))
    con.execute("""INSERT INTO quarantine SELECT batch_id, source, series_id, period, value, unit,
                   rule, family, reason, current_timestamp FROM q""")
    con.register("w", df.merge(warned, on="row_id"))
    con.execute("INSERT INTO warnings SELECT batch_id, series_id, period, value, rule, family FROM w")
    con.unregister("q")
    con.unregister("w")
    return df[~df["row_id"].isin(blocking["row_id"])], len(blocking), len(warned)
def apply_corrections(con, rows, batch_id):
    """Une correction ne touche jamais une table : elle est déclarée dans corrections.csv, puis rejouée."""
    fixes = pd.read_csv(CORRECTIONS, dtype=str)
    con.execute("DELETE FROM corrections_applied WHERE batch_id = ?", [batch_id])
    for fix in fixes[fixes["batch_id"] == batch_id].itertuples():
        hit = (rows["series_id"] == fix.series_id) & (rows["period"] == pd.Timestamp(fix.period))
        for old in rows.loc[hit, "value"]:
            con.execute("INSERT INTO corrections_applied VALUES (?, ?, ?, ?, ?, ?, ?, current_timestamp)",
                        [batch_id, fix.series_id, fix.period, old, float(fix.value), fix.reason, fix.author])
        rows.loc[hit, "value"] = float(fix.value)
    return rows