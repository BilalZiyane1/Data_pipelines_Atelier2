"""Lance le pipeline de préparation : python prepare.py"""
from pipeline.runner import run


def show(r):
    line = (f"{r['batch_id']:<22} {r['rows_in']:>4} lues  {r['rows_ok']:>4} gardées  "
            f"{r['rows_quarantined']:>3} en quarantaine  {r['warnings']:>3} avertissement(s)  {r['status']}")
    print(line)
    if r["message"]:
        print(f"{'':<22} -> {r['message']}")


if __name__ == "__main__":
    results = run()
    for r in results:
        show(r)
    print(f"{len(results)} lot(s) préparé(s), {sum(r['status'] == 'publié' for r in results)} publié(s)")