"""Étape 4 : typer, puis aligner chaque ligne sur les référentiels."""
import re
from pathlib import Path

import pandas as pd

REF = Path("reference")


def load_references():
    series = pd.read_csv(REF / "series.csv", dtype=str)
    currencies = pd.read_csv(REF / "currencies.csv", dtype=str)
    countries = pd.read_csv(REF / "countries.csv", dtype=str)
    return {"series": series.to_dict("records"),
            "currencies": dict(zip(currencies["alias"], currencies["iso"])),
            "countries": dict(zip(countries["alias"], countries["iso3"]))}
    
def match_series(source, series_id, refs):
    """Première ligne du référentiel dont le motif reconnaît la série entière."""
    for rule in refs["series"]:
        if rule["source"] != source:
            continue
        m = re.fullmatch(rule["pattern"], series_id)
        if m:
            parts = m.groupdict()
            if "currency" in parts:
                parts["currency"] = refs["currencies"].get(parts["currency"], parts["currency"])
            if "country" in parts:
                parts["country"] = refs["countries"].get(parts["country"], parts["country"])
            return {"indicator": rule["indicator"].format(**parts),
                    "country": rule["country"].format(**parts),
                    "priority": int(rule["priority"]),
                    "currency": parts.get("currency")}
    return {"indicator": None, "country": None, "priority": 99, "currency": None}

def unit_scale(unit, refs):
    """'MAD pour 100 JPY' -> (100, 'MAD pour 1 JPY') ; les autres unités restent telles quelles."""
    m = re.fullmatch(r"(\w+) pour (\d+) (\w+)", unit or "")
    if not m:
        return 1, unit
    currency = refs["currencies"].get(m.group(3), m.group(3))
    return int(m.group(2)), f"{m.group(1)} pour 1 {currency}"


def standardize(rows, refs):
    df = rows.copy()
    df["period"] = pd.to_datetime(df["period"], errors="coerce")
    df["value"] = pd.to_numeric(df["value"], errors="coerce")
    matched = pd.DataFrame(
        [match_series(s, i, refs) for s, i in zip(df["source"], df["series_id"])],
        index=df.index,
        columns=["indicator", "country", "priority", "currency"],
    )
    df = pd.concat([df, matched], axis=1)
    scales = df["unit"].map(lambda u: unit_scale(u, refs))
    df["value"] = df["value"] / scales.str[0]
    df["unit"] = scales.str[1]
    known = set(refs["currencies"].values())
    df["currency_known"] = df["currency"].map(lambda c: pd.isna(c) or c in known)
    df["country_known"] = df["country"].isin(set(refs["countries"].values()))
    return df