"""Lance le pipeline de préparation : python prepare.py"""
from pipeline.runner import run
import argparse

def show(r):
    line = (f"{r['batch_id']:<22} {r['rows_in']:>4} lues  {r['rows_ok']:>4} gardées  "
            f"{r['rows_quarantined']:>3} en quarantaine  {r['warnings']:>3} avertissement(s)  {r['status']}")
    print(line)
    if r["message"]:
        print(f"{'':<22} -> {r['message']}")

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--batch", help="prépare un seul lot, par exemple bam-20261203")
    parser.add_argument("--replay-quarantine", action="store_true", help="rejoue les lots qui ont des lignes en quarantaine")
    parser.add_argument("--rebuild", action="store_true", help="jette tout le propre et le recalcule depuis le brut")
    args = parser.parse_args()
    mode = "all" if args.rebuild else "quarantine" if args.replay_quarantine else "pending"
    results = run(mode, args.batch)
    for result in results:
        show(result)
