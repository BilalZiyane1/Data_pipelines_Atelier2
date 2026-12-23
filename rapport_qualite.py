"""Le rapport de qualité du pipeline de préparation : python rapport_qualite.py"""
from pipeline.store import connect

con = connect()
q = lambda sql: con.execute(sql).fetchall()

print("RAPPORT DE QUALITÉ DE L'OBSERVATOIRE")
print("=" * 60)

print("\nLots préparés")
for source, n, published, held, rows in q("""
    SELECT source, count(*), count(*) FILTER (WHERE status = 'publié'), count(*) FILTER (WHERE status = 'retenu'),
           sum(rows_ok) FROM prep_batches GROUP BY 1 ORDER BY 1"""):
    print(f"  {source:<10} {n:>3} lots, {published:>3} publié(s), {held} retenu(s), {rows:>5} lignes gardées")
for batch, message in q("SELECT batch_id, message FROM prep_batches WHERE status = 'retenu' ORDER BY 1"):
    print(f"  retenu : {batch}, {message}")
    
print("\nQuarantaine (lignes mises de côté, avec leur motif)")
for batch, series, period, value, reason in q("""
    SELECT batch_id, series_id, period, value, reason FROM quarantine ORDER BY batch_id, series_id"""):
    print(f"  {batch:<14} {series:<12} {period}  {value:>10.4f}  {reason}")

print("\nAvertissements (lignes gardées, à surveiller)")
for rule, family, n, example in q("""
    SELECT rule, family, count(*), min(concat(series_id, ' ', strftime(period, '%Y-%m-%d')))
    FROM warnings GROUP BY 1, 2 ORDER BY 3 DESC"""):
    print(f"  {rule:<22} {family:<10} {n:>3}   par exemple {example}")
    
print("\nCorrections appliquées (journal)")
for batch, series, period, old, new, reason, author in q("""
    SELECT batch_id, series_id, period, old_value, new_value, reason, author FROM corrections_applied ORDER BY 1, 2"""):
    print(f"  {batch} {series} {period} : {old} remplacé par {new}, {reason} ({author})")
    
print("\nDoublons écartés par la règle de survie")
for indicator, n in q("""
    SELECT indicator, count(*) - count(DISTINCT (country, period)) FROM candidates
    GROUP BY 1 HAVING count(*) > count(DISTINCT (country, period)) ORDER BY 1"""):
    print(f"  {indicator:<14} {n} ligne(s) écartée(s)")


total = q("SELECT count(*) FROM clean_observations")[0][0]
versions = q("SELECT list(DISTINCT rules_sha) FROM prep_batches")[0][0]
print(f"\nTable propre : {total} observations. Règles et référentiels utilisés : {', '.join(versions)}")