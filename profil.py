"""Profiler le brut avant d'écrire la moindre règle : python profil.py, ou python profil.py 3 4 pour certaines sections"""

import sys
import pandas as pd 

from pipeline.store import connect

pd.set_option("display.width",160)
con=connect()

def show(title, sql):
    sections = sys.argv[1:]
    section_number = title.split(".", 1)[0]

    if sections and section_number not in sections:
        return

    print(f"\n{title}")
    print(con.execute(sql).fetchdf().to_string(index=False))
    
show("1. Volume par source", """
    SELECT _source AS source, count(*) AS lignes, count(DISTINCT series_id) AS series,
           count(DISTINCT _batch_id) AS lots, min(period) AS debut, max(period) AS fin
    FROM brut.observations GROUP BY 1 ORDER BY 1""")


show("2. Types, vides et plages", """
    SELECT column_name AS colonne, column_type AS type, min, max, approx_unique AS distincts,
           null_percentage AS vides
    FROM (SUMMARIZE brut.observations)
    WHERE column_name IN ('series_id', 'period', 'value', 'unit', 'version')""")

show("3. Unités", """
    SELECT _source AS source, unit AS unite, count(*) AS lignes
    FROM brut.observations GROUP BY ALL ORDER BY 1, 2""")


show("4. Codes devise des cours de change", """
    SELECT regexp_extract(series_id, 'FX_(\\w+)_MAD', 1) AS devise, count(*) AS lignes,
           min(period) AS premier_jour, max(period) AS dernier_jour
    FROM brut.observations WHERE series_id LIKE 'FX_%' GROUP BY 1 ORDER BY 1""")

show("5. Cours suspects : nuls, ou qui bougent de plus de 5 % en un jour", """
    SELECT series_id, period, value,
           round(value / lag(value) OVER (PARTITION BY series_id ORDER BY period) - 1, 3) AS variation
    FROM brut.observations WHERE series_id LIKE 'FX_%'
    QUALIFY value <= 0 OR abs(variation) > 0.05
    ORDER BY period, series_id""")

show("6. Une même clé plusieurs fois : révisions et noms différents", """
    SELECT 'révision' AS cas, series_id AS series, period, list(value ORDER BY version) AS valeurs
    FROM brut.observations GROUP BY series_id, period HAVING count(*) > 1
    UNION ALL
    SELECT 'indice national', string_agg(series_id, ', ' ORDER BY series_id), period, list(value ORDER BY series_id)
    FROM brut.observations WHERE series_id IN ('CPI_TOTAL', 'NOTE_DIV_ENSEMBLE', 'NOTE_CITY_ENSEMBLE')
    GROUP BY period HAVING count(*) > 1
    ORDER BY 1, 3""")