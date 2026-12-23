"""Étape 5 : une seule ligne par clé métier ; la règle de survie dit laquelle gagne."""
KEY = "indicator, country, period"
SURVIVAL = "priority, version DESC, loaded_at DESC"


def rebuild_clean(con):
    """La table propre = pour chaque clé, la meilleure candidate."""
    con.execute(f"""
        CREATE OR REPLACE TABLE clean_observations AS
        SELECT * FROM candidates
        QUALIFY row_number() OVER (PARTITION BY {KEY} ORDER BY {SURVIVAL}) = 1
    """)


def add_previous(con, df):
    """La dernière valeur publiée avant la période de chaque ligne, pour les règles de variation."""
    con.register("batch", df)
    out = con.execute("""
        SELECT b.*, c.value AS previous_value
        FROM batch AS b
        ASOF LEFT JOIN clean_observations AS c
          ON b.indicator = c.indicator AND b.country = c.country AND b.period > c.period
        ORDER BY b.row_id
    """).df()
    con.unregister("batch")
    return out