"""
Collect measured execution times from the run logs into one metrics file.

The marking scheme's Scalability component names "execution time" explicitly.
Every phase already logs `[label] done in Ns` through spark_utils.timed(), so
this reads those lines rather than re-timing anything -- the numbers are the
ones the real runs produced.

  python src/reporting/collect_timings.py
"""
import json
import re

from common import config

LOGS = config.ROOT / "logs"
PAT = re.compile(r"\[([^\]]+)\] done in ([0-9.]+)s")

# (log file, label in that log, phase, what it shows)
ROWS = [
    ("run_all.log", "write parquet", "Ingest", "bz2 TSV -> Parquet, 11 M rows"),
    ("full.log", "deduplicate on revision_id", "Prepare", "dropDuplicates on 11 M rows"),
    ("run_all.log", "write prepared parquet", "Prepare", "write cleaned table"),
    ("full.log", "edit-level features", "Features", "35 columns, narrow ops, no shuffle"),
    ("full.log", "editor-level aggregation", "Features", "groupBy + window: full shuffle"),
    ("run_all.log", "comment TF-IDF + SVD", "Features", "SVD fit on 15% sample (first version)"),
    ("full.log", "comment TF-IDF + SVD", "Features", "SVD fit on 4% sample (fixed)"),
    ("pb_rdd2.log", "count revisions (forces the parse)", "RDD", "first action: decompress + parse"),
    ("pb_rdd2.log", "edits per namespace", "RDD", "reduceByKey off persisted RDD"),
    ("pb_rdd2.log", "comment word count (flatMap)", "RDD", "flatMap over 51.7 M tokens"),
    ("pc_sql3.log", "DataFrame groupBy namespace", "SQL", "DataFrame API"),
    ("pc_sql3.log", "Spark SQL groupBy namespace (same query)", "SQL", "same query in Spark SQL"),
]

# classification fits are logged as "[model__features] done in Ns"
MODELS = ["logistic_regression__structural", "random_forest__structural",
          "gbt__structural", "logistic_regression__full",
          "random_forest__full", "gbt__full"]


def read(name):
    p = LOGS / name
    if not p.exists():
        return {}
    text = p.read_text(errors="replace").replace("\r", "\n")
    out = {}
    for label, secs in PAT.findall(text):
        out[label] = float(secs)        # last occurrence wins
    return out


def main():
    cache = {}
    stages = []
    for log, label, phase, note in ROWS:
        t = cache.setdefault(log, read(log)).get(label)
        if t is not None:
            stages.append({"phase": phase, "step": label, "seconds": t, "note": note})

    fits = []
    full = cache.setdefault("full.log", read("full.log"))
    for m in MODELS:
        if m in full:
            fits.append({"model": m, "seconds": full[m]})

    # derived comparisons the report quotes
    def get(log, label):
        return cache.setdefault(log, read(log)).get(label)

    svd_before = get("run_all.log", "comment TF-IDF + SVD")
    svd_after = get("full.log", "comment TF-IDF + SVD")
    narrow = get("full.log", "edit-level features")
    wide = get("full.log", "editor-level aggregation")
    parse = get("pb_rdd2.log", "count revisions (forces the parse)")
    cached = get("pb_rdd2.log", "edits per namespace")

    out = {
        "stages": stages, "model_fits": fits,
        "svd_speedup": svd_before / svd_after if svd_before and svd_after else None,
        "svd_before_s": svd_before, "svd_after_s": svd_after,
        "narrow_s": narrow, "wide_s": wide,
        "wide_over_narrow": wide / narrow if wide and narrow else None,
        "rdd_parse_s": parse, "rdd_cached_s": cached,
        "cache_speedup": parse / cached if parse and cached else None,
        "total_model_fit_s": sum(f["seconds"] for f in fits),
    }
    # self-check: a timing table with nothing in it means the logs moved
    assert stages, "no timings found -- were the logs deleted or renamed?"
    (config.METRICS / "execution_times.json").write_text(json.dumps(out, indent=2))

    print(f"  {len(stages)} stage timings, {len(fits)} model fits")
    print(f"  SVD fit {svd_before:.1f}s -> {svd_after:.1f}s "
          f"({out['svd_speedup']:.1f}x faster)")
    print(f"  narrow features {narrow:.1f}s vs wide shuffle {wide:.1f}s "
          f"({out['wide_over_narrow']:.0f}x)")
    print(f"  RDD parse {parse:.1f}s vs cached action {cached:.1f}s "
          f"({out['cache_speedup']:.0f}x)")
    print(f"  total classifier training: {out['total_model_fit_s']/60:.1f} min")
    print(f"  -> {config.METRICS / 'execution_times.json'}")


if __name__ == "__main__":
    main()
