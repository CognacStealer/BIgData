"""Run every phase in order. `python src/run_all.py [--start N] [--only NAME]`"""
import argparse
import subprocess
import sys
from pathlib import Path

# Stage 1 (Assignment 2) produces the cleaned table; Stage 2 (End Sem) builds on it.
PHASES = [
    ("stage1_spark/ingest",        "Stage 1 · ingest: bz2 TSV -> Parquet"),
    ("stage1_spark/prepare",       "Stage 1 · prepare: clean, label, null guard"),
    ("stage2_ml/features",         "Stage 2 · features: 35 numeric + SVD"),
    ("stage2_ml/classification",   "Stage 2 · classification: LR / RF / GBT"),
    ("stage2_ml/clustering",       "Stage 2 · clustering: KMeans / Bisecting / GMM"),
    ("stage2_ml/figures",          "Stage 2 · figures and tables"),
]

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--start", type=int, default=0, help="index to start from")
    ap.add_argument("--only", type=str, default=None)
    args = ap.parse_args()

    root = Path(__file__).resolve().parent
    todo = PHASES[args.start:]
    if args.only:
        todo = [p for p in PHASES if p[0] == args.only or p[0].endswith("/" + args.only)]

    for mod, desc in todo:
        print(f"\n### {desc}  ({mod})", flush=True)
        # -u: unbuffered, so progress is visible when output is redirected to a log
        rc = subprocess.call([sys.executable, "-u", str(root / f"{mod}.py")])
        if rc != 0:
            sys.exit(f"FAILED at {mod} (exit {rc})")
    print("\nAll phases complete.")

if __name__ == "__main__":
    main()
