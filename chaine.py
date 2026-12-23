"""La chaîne complète, de la source à la table propre : python chaine.py --from 2026-12-07 --to 2026-12-11"""
import argparse
import subprocess
import sys

parser = argparse.ArgumentParser()
parser.add_argument("--from", dest="start", required=True)
parser.add_argument("--to", dest="end", required=True)
args = parser.parse_args()

print("1. Ingestion (atelier 1)", flush=True)
subprocess.run([sys.executable, "ingest.py", "--from", args.start, "--to", args.end], cwd="../../atelier1_fourni/atelier1", check=True)
print("\n2. Préparation et qualité (atelier 2)", flush=True)
subprocess.run([sys.executable, "prepare.py"], check=True)
print("\n3. Rapport de qualité", flush=True)
subprocess.run([sys.executable, "rapport_qualite.py"], check=True)