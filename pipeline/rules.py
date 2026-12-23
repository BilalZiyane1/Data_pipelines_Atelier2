"""Étape 3 : les règles de qualité, déclarées dans rules.toml et évaluées en SQL."""
import tomllib
from pathlib import Path

import pandas as pd


def load_rules(path="rules.toml"):
    return tomllib.loads(Path(path).read_text(encoding="utf-8"))["rules"]

def evaluate(con, df, rules):
    """Une ligne par violation : quelle ligne, quelle règle, quelle sévérité."""
    con.register("batch", df)
    found = []
    for rule in rules:
        sql = f"SELECT row_id FROM batch WHERE ({rule.get('where', 'true')}) AND NOT coalesce(({rule['check']}), false)"
        for (row_id,) in con.execute(sql).fetchall():
            found.append({"row_id": row_id, "rule": rule["name"], "family": rule["family"],
                          "severity": rule["severity"], "reason": rule["reason"]})
    con.unregister("batch")
    return pd.DataFrame(found, columns=["row_id", "rule", "family", "severity", "reason"])