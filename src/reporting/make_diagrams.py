"""
Render the two diagrams the Assignment 2 brief names as deliverables:

  Part A -> Spark architecture diagram  (driver, cluster manager, executors)
  Part D -> analytics workflow diagram  (Input -> RDD -> DataFrame -> Output)

Written as figures rather than ASCII so they embed in the report and the deck.

  source env.sh && python src/reporting/make_diagrams.py
"""
import json

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import FancyArrowPatch, FancyBboxPatch

from common import config

BLUE, DARK, ORANGE, GREY = "#4472C4", "#1F3864", "#ED7D31", "#767171"
FILL, FILL2 = "#DEE7F7", "#FBE5D6"


def box(ax, x, y, w, h, title, lines, fill=FILL, edge=BLUE, fs=8.5):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.012",
                                linewidth=1.3, edgecolor=edge, facecolor=fill))
    ax.text(x + w / 2, y + h - 0.045, title, ha="center", va="top",
            fontsize=fs + 1.2, fontweight="bold", color=DARK)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, y + h - 0.098 - i * 0.044, ln, ha="center", va="top",
                fontsize=fs, color="#333333")


def arrow(ax, p, q, color=GREY, style="-|>"):
    ax.add_patch(FancyArrowPatch(p, q, arrowstyle=style, mutation_scale=13,
                                 linewidth=1.3, color=color,
                                 shrinkA=2, shrinkB=2))


def architecture():
    fig, ax = plt.subplots(figsize=(10.5, 6.0))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

    # title first, with the boxes starting well below it
    ax.text(0.50, 0.985,
            "Spark Architecture — this project runs local[*] on 12 cores:",
            ha="center", va="top", fontsize=10.5, fontweight="bold", color=DARK)
    ax.text(0.50, 0.935, "driver and executors are threads inside one JVM",
            ha="center", va="top", fontsize=9, style="italic", color=GREY)

    box(ax, 0.28, 0.655, 0.44, 0.235, "DRIVER PROGRAM",
        ["SparkSession / SparkContext",
         "builds the DAG, splits stages at shuffles",
         "broadcasts the SVD matrix V (2048 x 24)"])

    box(ax, 0.28, 0.415, 0.44, 0.165, "CLUSTER MANAGER",
        ["Spark's built-in local scheduler",
         "(YARN / Kubernetes / Standalone on a cluster)"],
        fill=FILL2, edge=ORANGE)

    for i, x in enumerate([0.025, 0.365, 0.705]):
        box(ax, x, 0.145, 0.27, 0.205, f"EXECUTOR {i + 1}",
            ["runs tasks on partitions", "caches / persists data",
             "returns results to driver"])

    arrow(ax, (0.50, 0.655), (0.50, 0.582))
    ax.text(0.515, 0.622, "1. request resources", fontsize=8, color=GREY)
    for x in (0.16, 0.50, 0.84):
        arrow(ax, (0.50, 0.415), (x, 0.352))
    ax.text(0.695, 0.388, "2. launch executors / send tasks",
            fontsize=8, color=GREY)

    ax.add_patch(FancyBboxPatch((0.025, 0.015), 0.95, 0.085,
                                boxstyle="round,pad=0.012", linewidth=1.2,
                                edgecolor=GREY, facecolor="#F2F2F2"))
    ax.text(0.50, 0.058,
            "STORAGE   simplewiki.all-time.tsv.bz2 (951 MB)  ->  "
            "data/parquet/  ->  data/features/     (HDFS or S3 on a cluster)",
            ha="center", va="center", fontsize=8.5, color=DARK)

    fig.savefig(config.FIGURES / "spark_architecture.png", dpi=150,
                bbox_inches="tight"); plt.close(fig)
    return config.FIGURES / "spark_architecture.png"


def workflow(ing, rdd, prep, sql, clf):
    fig, ax = plt.subplots(figsize=(11.5, 4.2))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")

    stages = [
        (0.015, "INPUT DATA", [f"{ing['raw_rows']:,} dump rows",
                               "951 MB bz2 TSV", "78 columns"], FILL2, ORANGE),
        (0.268, "RDD PROCESSING", [f"textFile -> {rdd['num_partitions']} partitions",
                                   "map / filter / flatMap",
                                   "reduceByKey, persist"], FILL, BLUE),
        (0.521, "DATAFRAME PROCESSING", [f"{ing['columns_kept']} of 78 cols -> Parquet",
                                         f"clean -> {prep['rows_final']:,} rows",
                                         "groupBy / agg / Spark SQL"], FILL, BLUE),
        (0.774, "ANALYTICAL OUTPUT", [f"{rdd['total_comment_tokens']:,} tokens",
                                      "namespace + revert rates",
                                      f"MLlib ROC-AUC {clf:.4f}"], FILL2, ORANGE),
    ]
    for x, title, lines, fill, edge in stages:
        box(ax, x, 0.36, 0.211, 0.37, title, lines, fill=fill, edge=edge, fs=8.5)
    for x in (0.226, 0.479, 0.732):
        arrow(ax, (x, 0.545), (x + 0.040, 0.545))

    ax.text(0.5, 0.27, "every stage persists Parquet, so any stage re-runs alone",
            ha="center", fontsize=8.5, style="italic", color=GREY)
    ax.text(0.5, 0.15, "src/stage1_spark/   ->   src/stage2_ml/   ->   reports/metrics/",
            ha="center", fontsize=8.5, color=DARK, family="monospace")
    ax.text(0.5, 0.95, "Spark Analytics Workflow (Part D)",
            ha="center", va="top", fontsize=10.5, fontweight="bold", color=DARK)
    fig.tight_layout()
    out = config.FIGURES / "spark_workflow.png"
    fig.savefig(out, dpi=150, bbox_inches="tight"); plt.close(fig)
    return out


def progression(prep, rdd, stm, clf_best, tun, live):
    """How Assignment 2 (Stage 1) extends into the End-Sem project (Stage 2),
    and how the two combine into the live classifier (Stage 3)."""
    fig, ax = plt.subplots(figsize=(12, 6.2))
    ax.set_xlim(-0.02, 1.02); ax.set_ylim(-0.2, 1); ax.axis("off")
    ax.text(0.5, 0.975, "From Assignment 2 to the Final Project",
            ha="center", va="top", fontsize=13, fontweight="bold", color=DARK)

    stages = [
        (0.000, "STAGE 1  ·  ASSIGNMENT 2", "Spark foundations", FILL2, ORANGE, [
            "ingest: 951 MB bz2 -> Parquet",
            f"prepare: clean + label, {prep['rows_final']/1e6:.1f} M rows",
            "RDD: map / filter / flatMap",
            "      reduceByKey",
            "Spark SQL analytics",
            f"Structured Streaming, {stm['batches_processed']} batches",
            "src/stage1_spark/"]),
        (0.365, "STAGE 2  ·  END-SEM PROJECT", "machine learning on Stage 1", FILL, BLUE, [
            "35 features + 24-dim SVD",
            "classification: LR / RF / GBT",
            f"  best ROC-AUC {clf_best:.4f}",
            "clustering: 3 algorithms, k=2..8",
            "tuning: CrossValidator grid" if tun else "",
            "actor-disjoint evaluation",
            "src/stage2_ml/"]),
        (0.730, "STAGE 3  ·  COMBINED", "a live bot classifier", "#E9F5EC", "#1F8A4C", [
            "Stage 1's streaming",
            "  + Stage 2's trained model",
            "scores real Wikipedia edits",
            "  as they arrive",
            (f"live accuracy {100*live['accuracy']:.1f}%" if live else ""),
            "browser dashboard",
            "src/stage3_live/"]),
    ]
    W, H, Y = 0.27, 0.74, 0.10
    for x, title, sub, fill, edge, lines in stages:
        ax.add_patch(FancyBboxPatch((x, Y), W, H, boxstyle="round,pad=0.012",
                                    linewidth=1.6, edgecolor=edge, facecolor=fill))
        ax.text(x + W/2, Y + H - 0.04, title, ha="center", va="top",
                fontsize=10.5, fontweight="bold", color=DARK)
        ax.text(x + W/2, Y + H - 0.10, sub, ha="center", va="top",
                fontsize=9, style="italic", color=GREY)
        body = [l for l in lines if l]
        for i, ln in enumerate(body):
            last = i == len(body) - 1
            ax.text(x + 0.022, Y + H - 0.185 - i * 0.068, ln, ha="left", va="top",
                    fontsize=8.6 if last else 9.2,
                    family="monospace" if last else None,
                    color=edge if last else "#333333",
                    fontweight="bold" if last else "normal")

    arrow(ax, (0.287, 0.47), (0.358, 0.47))
    ax.text(0.3225, 0.51, "cleaned\ntable", ha="center", va="bottom", fontsize=8, color=GREY)
    arrow(ax, (0.652, 0.47), (0.723, 0.47))
    ax.text(0.6875, 0.51, "trained\nmodel", ha="center", va="bottom", fontsize=8, color=GREY)
    ax.add_patch(FancyArrowPatch((0.135, Y), (0.865, Y), connectionstyle="arc3,rad=0.22",
                                 arrowstyle="-|>", mutation_scale=13, linewidth=1.3,
                                 color=ORANGE, linestyle="--"))
    ax.text(0.5, -0.17, "Stage 1's Structured Streaming feeds Stage 3",
            ha="center", fontsize=8.5, color=ORANGE, style="italic")
    out = config.FIGURES / "project_progression.png"
    fig.savefig(out, dpi=150, bbox_inches="tight"); plt.close(fig)
    return out


def cbox(ax, x, y, w, h, title, lines, fill=FILL, edge=BLUE, fs=9, step=0.034):
    """Like box(), but the text block is centred vertically, for short boxes."""
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.008",
                                linewidth=1.3, edgecolor=edge, facecolor=fill))
    top = y + h / 2 + (len(lines) * step) / 2 + step / 3
    ax.text(x + w / 2, top, title, ha="center", va="center",
            fontsize=fs + 1.2, fontweight="bold", color=DARK)
    for i, ln in enumerate(lines):
        ax.text(x + w / 2, top - (i + 1) * step - 0.004, ln, ha="center", va="center",
                fontsize=fs, color="#333333")


def ml_design(prep, feat):
    """Stage 2 as a flowchart: features -> classification and clustering branches."""
    fig, ax = plt.subplots(figsize=(11, 7.4))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    G, FG = "#1F8A4C", "#E9F5EC"

    cbox(ax, 0.30, 0.89, 0.40, 0.09, "PREPARED TABLE (Parquet)",
        [f"{prep['rows_final']:,} labelled edits"], fill=FILL2, edge=ORANGE)
    feats = [(0.02, "EDIT FEATURES", [f"{feat['n_numeric_edit_features']} numbers per edit",
                                      "narrow transformations"]),
             (0.35, "COMMENT TEXT", [f"TF-IDF, {feat['tfidf_buckets']:,} buckets",
                                     f"SVD down to {feat['svd_k']}"]),
             (0.68, "EDITOR FEATURES", [f"{feat['n_editor_features']} per account",
                                        "groupBy + window"])]
    for x, t, l in feats:
        cbox(ax, x, 0.71, 0.30, 0.12, t, l)
    for x in (0.17, 0.50, 0.83):
        arrow(ax, (0.50, 0.89), (x, 0.83))

    # classification branch (left)
    cbox(ax, 0.02, 0.53, 0.63, 0.11, "ACTOR-DISJOINT SPLIT",
        ["hash(account) mod 100: 80% train, 20% test, 0 shared accounts"])
    arrow(ax, (0.17, 0.71), (0.17, 0.64)); arrow(ax, (0.50, 0.71), (0.50, 0.64))
    cbox(ax, 0.02, 0.36, 0.63, 0.11, "ML PIPELINE",
        ["StringIndexer, OneHotEncoder, VectorAssembler, StandardScaler"])
    arrow(ax, (0.335, 0.53), (0.335, 0.47))
    for i, (name, sub) in enumerate([("Logistic Regr.", "L2, 50 iter"),
                                     ("Random Forest", "40 trees, depth 10"),
                                     ("GBT", "30 trees, depth 5")]):
        x = 0.02 + i * 0.215
        cbox(ax, x, 0.19, 0.20, 0.11, name, [sub], fill=FG, edge=G)
        arrow(ax, (0.335, 0.36), (x + 0.10, 0.30))
    cbox(ax, 0.02, 0.02, 0.63, 0.11, "EVALUATION",
        ["accuracy, precision, recall, F1, ROC-AUC, PR-AUC; CrossValidator"],
        fill=FILL2, edge=ORANGE)
    for i in range(3):
        arrow(ax, (0.12 + i * 0.215, 0.19), (0.335, 0.13))

    # clustering branch (right)
    cbox(ax, 0.70, 0.53, 0.28, 0.11, "SCALE + FILTER", [">= 5 edits, z-score"])
    arrow(ax, (0.83, 0.71), (0.84, 0.64))
    cbox(ax, 0.70, 0.27, 0.28, 0.20, "CLUSTERING, k = 2..8",
        ["K-Means", "Bisecting K-Means", "Gaussian Mixture"], fill=FG, edge=G)
    arrow(ax, (0.84, 0.53), (0.84, 0.47))
    cbox(ax, 0.70, 0.02, 0.28, 0.17, "CLUSTER QUALITY",
        ["silhouette", "purity vs. baseline", "bot lift per cluster"], fill=FILL2, edge=ORANGE)
    arrow(ax, (0.84, 0.27), (0.84, 0.19))

    out = config.FIGURES / "ml_design.png"
    fig.savefig(out, dpi=150, bbox_inches="tight"); plt.close(fig)
    return out


def live_design(live):
    """Stage 3: live feed -> Structured Streaming -> model -> dashboard."""
    fig, ax = plt.subplots(figsize=(11, 4.6))
    ax.set_xlim(0, 1); ax.set_ylim(0, 1); ax.axis("off")
    top = [("WIKIMEDIA FEED", ["EventStreams (SSE)", "every edit, every wiki"]),
           ("COLLECTOR", ["writes small", "JSON files"]),
           ("STRUCTURED STREAMING", ["file source,", "one file per trigger"]),
           ("LIVE FEATURES", ["25 numbers per edit", "+ namespace"])]
    bottom = [("RANDOM FOREST", ["40 trees, depth 10", "trained on the dump"]),
              ("THRESHOLD", [f"bot if p >= {live['threshold']:.2f}", "(calibrated live)"]),
              ("CHECK vs. TRUTH", ["every event carries", "its own bot flag"]),
              ("DASHBOARD", ["browser + console", f"{100*live['accuracy']:.1f}% accuracy"])]
    W, H = 0.22, 0.30
    xs = [0.01 + i * 0.25 for i in range(4)]
    for x, (t, l) in zip(xs, top):
        cbox(ax, x, 0.62, W, H, t, l, fs=8.5, step=0.075)
    for x, (t, l) in zip(reversed(xs), bottom):
        cbox(ax, x, 0.08, W, H, t, l, fill=FILL2 if t == "DASHBOARD" else FILL,
            edge=ORANGE if t == "DASHBOARD" else BLUE, fs=8.5, step=0.075)
    for x in xs[:-1]:
        arrow(ax, (x + W, 0.77), (x + 0.25, 0.77))
        arrow(ax, (x + 0.25, 0.23), (x + W, 0.23))
    arrow(ax, (xs[-1] + W / 2, 0.62), (xs[-1] + W / 2, 0.38))
    out = config.FIGURES / "live_design.png"
    fig.savefig(out, dpi=150, bbox_inches="tight"); plt.close(fig)
    return out


def main():
    j = lambda n: json.loads((config.METRICS / f"{n}.json").read_text())
    ing, rdd, prep, sql = j("p00_ingest"), j("pb_rdd"), j("p03_prepare"), j("pc_sql")
    clf = j("p05_classification")
    best = clf["results"][clf["best_model"]]["roc_auc"]
    print(" ", architecture())
    print(" ", workflow(ing, rdd, prep, sql, best))
    opt = lambda n: j(n) if (config.METRICS / f"{n}.json").exists() else None
    print(" ", progression(prep, rdd, j("pe_streaming"), best,
                           opt("p05_tuning"), opt("pf_live_demo")))
    print(" ", ml_design(prep, j("p04_features")))
    if opt("pf_live_demo"):
        print(" ", live_design(j("pf_live_demo")))


if __name__ == "__main__":
    main()
