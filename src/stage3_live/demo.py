"""
LIVE DEMO: classify real Wikimedia edits as they happen, on a browser dashboard.

A producer thread feeds edits into a watch directory; Spark Structured
Streaming reads that directory as a file source and, inside foreachBatch,
applies the saved PipelineModel to every arriving edit. After each micro-batch
the running results are written to a JSON file that a small dashboard page
polls, so an audience watches the classification happen.

Two sources:
  live    -- the Wikimedia Recent Changes feed over Server-Sent Events
  replay  -- a saved JSONL capture of that feed, for a room with no internet

Because every event carries its own `bot` flag, each prediction is graded
against ground truth the instant it is made.

  source env.sh && python src/stage3_live/demo.py                  # live, dashboard
  source env.sh && python src/stage3_live/demo.py --replay         # offline
"""
import argparse
import http.server
import json
import shutil
import socketserver
import sys
import threading
import time
from collections import Counter, deque
from functools import partial

import requests
from pyspark.ml import PipelineModel
from pyspark.ml.functions import vector_to_array
from pyspark.sql import functions as F
from pyspark.sql.types import (BooleanType, LongType, StringType, StructField,
                               StructType)

from common import config
from stage3_live.live_features import add_live_features
from common.spark_utils import get_spark, save_metrics

URL = "https://stream.wikimedia.org/v2/stream/recentchange"
UA = "MMD-term-project/1.0 (student coursework; contact via course staff)"
MODEL_DIR = config.ROOT / "models" / "live_bot_rf"
THRESH_FILE = MODEL_DIR / "threshold.json"
WATCH = config.ROOT / "data" / "live_in"
CKPT = config.ROOT / "data" / "live_ckpt"
DASH_SRC = config.ROOT / "src" / "stage3_live" / "dashboard"
DASH_RUN = config.ROOT / "data" / "live_dash"
REPLAY_FILE = config.ROOT / "data" / "raw" / "live.jsonl"
BINS = 20

SCHEMA = StructType([
    StructField("ts", StringType()), StructField("namespace", LongType()),
    StructField("minor", BooleanType()), StructField("comment", StringType()),
    StructField("length_old", LongType()), StructField("length_new", LongType()),
    StructField("user", StringType()), StructField("bot", BooleanType()),
    StructField("wiki", StringType()), StructField("title", StringType()),
])

C = {"g": "\033[92m", "r": "\033[91m", "y": "\033[93m", "b": "\033[94m",
     "d": "\033[90m", "B": "\033[1m", "0": "\033[0m"}
STATE = {"n": 0, "correct": 0, "cm": Counter(), "batches": 0, "stop": False,
         "recent": deque(maxlen=40), "history": [],
         "hist_bot": [0] * BINS, "hist_human": [0] * BINS,
         "wikis": Counter(), "feed_status": "starting"}
META = {}


def rule(ch="─", n=100):
    return C["d"] + ch * n + C["0"]


# ------------------------------------------------------------------- sources
def to_record(ev, length_old, length_new):
    return {
        "ts": time.strftime("%Y-%m-%d %H:%M:%S",
                            time.gmtime(ev.get("timestamp") or 0)),
        "namespace": ev.get("namespace"), "minor": bool(ev.get("minor")),
        "comment": ev.get("comment") or "",
        "length_old": length_old, "length_new": length_new,
        "user": ev.get("user") or "", "bot": bool(ev.get("bot")),
        "wiki": ev.get("wiki") or "", "title": ev.get("title") or "",
    }


def iter_live():
    with requests.get(URL, headers={"User-Agent": UA},
                      stream=True, timeout=60) as r:
        r.raise_for_status()
        STATE["feed_status"] = "connected"
        print(f"{C['g']}  [feed] connected to {URL}{C['0']}", flush=True)
        for line in r.iter_lines(decode_unicode=True):
            if not line or not line.startswith("data: "):
                continue
            try:
                ev = json.loads(line[6:])
            except json.JSONDecodeError:
                continue
            if ev.get("type") != "edit":
                continue
            ln = ev.get("length") or {}
            yield to_record(ev, ln.get("old"), ln.get("new"))


def iter_replay(path):
    """Replay a saved capture, looping, so the demo needs no network."""
    rows = []
    for line in path.read_text(encoding="utf8").splitlines():
        try:
            ev = json.loads(line)
        except json.JSONDecodeError:
            continue
        if ev.get("type") == "edit":
            rows.append(to_record(ev, ev.get("length_old"), ev.get("length_new")))
    if not rows:
        raise SystemExit(f"no edit events in {path}")
    STATE["feed_status"] = f"replaying {len(rows)} captured edits"
    print(f"{C['g']}  [feed] replaying {len(rows)} captured edits "
          f"from {path.name}{C['0']}", flush=True)
    while True:
        yield from rows


def producer(source, minutes, per_file, delay):
    """Batch events into files and rotate them into WATCH atomically."""
    deadline = time.time() + minutes * 60
    buf, fileno = [], 0
    try:
        for rec in source:
            if time.time() > deadline or STATE["stop"]:
                break
            buf.append(rec)
            if len(buf) >= per_file:
                tmp = WATCH / f".b{fileno:04d}.tmp"
                tmp.write_text("\n".join(json.dumps(x, ensure_ascii=False)
                                         for x in buf), encoding="utf8")
                tmp.rename(WATCH / f"b{fileno:04d}.json")  # never a half file
                buf, fileno = [], fileno + 1
                time.sleep(delay)
    except Exception as e:
        STATE["feed_status"] = f"feed stopped: {e}"
        print(f"{C['r']}  [feed] stopped: {e}{C['0']}", flush=True)
    STATE["stop"] = True


# ----------------------------------------------------------------- dashboard
def write_state():
    tp, fp = STATE["cm"][(True, True)], STATE["cm"][(False, True)]
    fn, tn = STATE["cm"][(True, False)], STATE["cm"][(False, False)]
    n = STATE["n"]
    snap = {
        **META, "now": time.time(), "feed_status": STATE["feed_status"],
        "finished": STATE["stop"] and STATE.get("drained", False),
        "n": n, "batches": STATE["batches"],
        "accuracy": STATE["correct"] / n if n else None,
        "precision": tp / (tp + fp) if tp + fp else None,
        "recall": tp / (tp + fn) if tp + fn else None,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn,
        "bot_share": (tp + fn) / n if n else None,
        "recent": list(STATE["recent"])[::-1],
        "history": STATE["history"][-120:],
        "hist_bot": STATE["hist_bot"], "hist_human": STATE["hist_human"],
        "wikis": STATE["wikis"].most_common(8),
    }
    tmp = DASH_RUN / ".state.json.tmp"
    tmp.write_text(json.dumps(snap), encoding="utf8")
    tmp.replace(DASH_RUN / "state.json")         # atomic swap


class QuietHandler(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()


def serve(port):
    handler = partial(QuietHandler, directory=str(DASH_RUN))
    socketserver.ThreadingTCPServer.allow_reuse_address = True
    httpd = socketserver.ThreadingTCPServer(("127.0.0.1", port), handler)
    threading.Thread(target=httpd.serve_forever, daemon=True).start()
    return httpd


# ------------------------------------------------------------------- scoring
def make_handler(model, show, thresh):
    def handle(batch_df, batch_id):
        if batch_df.rdd.isEmpty():
            return
        feats = add_live_features(batch_df)
        scored = (model.transform(feats)
                  .withColumn("p_bot", vector_to_array("probability")[1])
                  .withColumn("pred_bot", (F.col("p_bot") >= thresh).cast("int"))
                  .select("ts", "wiki", "title", "user", "bot",
                          "pred_bot", "p_bot")
                  .collect())
        STATE["batches"] += 1
        print(rule())
        print(f"{C['B']}  MICRO-BATCH {STATE['batches']}  "
              f"— {len(scored)} edits scored{C['0']}")
        for i, r in enumerate(scored):
            truth, pred = bool(r["bot"]), bool(int(r["pred_bot"]))
            ok = truth == pred
            p = float(r["p_bot"])
            STATE["n"] += 1
            STATE["correct"] += int(ok)
            STATE["cm"][(truth, pred)] += 1
            STATE["wikis"][r["wiki"]] += 1
            b = min(int(p * BINS), BINS - 1)
            STATE["hist_bot" if truth else "hist_human"][b] += 1
            STATE["recent"].append({
                "ts": r["ts"], "wiki": r["wiki"], "user": r["user"],
                "title": r["title"], "p": round(p, 4),
                "pred": pred, "truth": truth, "ok": ok})
            if i < show:
                mark = f"{C['g']}✓{C['0']}" if ok else f"{C['r']}✗{C['0']}"
                plabel = f"{C['y']}BOT  {C['0']}" if pred else f"{C['b']}HUMAN{C['0']}"
                print(f"  {mark} {plabel} p={p:.3f} actual={'bot' if truth else 'human':<5} "
                      f"{C['d']}{r['wiki'][:12]:<12} {(r['user'] or '')[:18]:<18}{C['0']}")
        acc = STATE["correct"] / STATE["n"]
        STATE["history"].append({"n": STATE["n"], "acc": round(acc, 4)})
        print(f"{C['B']}  running: {STATE['n']:,} classified | "
              f"accuracy {100*acc:.1f}%{C['0']}", flush=True)
        write_state()
    return handle


def load_threshold():
    """Spark's `prediction` column hardcodes 0.5, which makes this model answer
    "human" to almost everything on live data. Use the cutoff chosen by
    src/stage3_live/calibrate.py on a labelled live sample."""
    if THRESH_FILE.exists():
        return float(json.loads(THRESH_FILE.read_text())["threshold"])
    print(f"{C['y']}  [warn] no threshold.json; falling back to 0.5 "
          f"(run: make live-calibrate){C['0']}", flush=True)
    return 0.5


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=3.0)
    ap.add_argument("--per-file", type=int, default=6)
    ap.add_argument("--delay", type=float, default=2.0)
    ap.add_argument("--show", type=int, default=4, help="rows printed per batch")
    ap.add_argument("--replay", action="store_true",
                    help="replay the saved capture instead of the live feed")
    ap.add_argument("--port", type=int, default=8765)
    ap.add_argument("--no-serve", action="store_true")
    args = ap.parse_args()

    if not MODEL_DIR.exists():
        sys.exit(f"no saved model at {MODEL_DIR}\nRun: make live-train")
    if args.replay and not REPLAY_FILE.exists():
        sys.exit(f"no capture at {REPLAY_FILE}\nRun: make stream")

    for d in (WATCH, CKPT, DASH_RUN):
        if d.exists():
            shutil.rmtree(d)
        d.mkdir(parents=True, exist_ok=True)
    shutil.copy(DASH_SRC / "index.html", DASH_RUN / "index.html")

    thresh = load_threshold()
    META.update({
        "started": time.time(), "threshold": thresh, "minutes": args.minutes,
        "source": "replay of saved capture" if args.replay else "live EventStreams",
        "model": "Random Forest, 25 live features",
        "bins": BINS})
    write_state()

    if not args.no_serve:
        serve(args.port)
        print(f"\n  {C['B']}DASHBOARD  →  http://127.0.0.1:{args.port}{C['0']}"
              f"   (open this in a browser)\n", flush=True)

    spark = get_spark("pf_live_demo")
    print(rule("═"))
    print(f"{C['B']}  LIVE BOT CLASSIFICATION — {META['source']}{C['0']}")
    print(f"  threshold {thresh:.2f}  ·  {args.minutes:g} min  ·  "
          f"{args.per_file} edits per micro-batch")
    print(rule("═"), flush=True)

    model = PipelineModel.load(str(MODEL_DIR))
    source = iter_replay(REPLAY_FILE) if args.replay else iter_live()
    t = threading.Thread(target=producer,
                         args=(source, args.minutes, args.per_file, args.delay),
                         daemon=True)
    t.start()

    q = (spark.readStream.schema(SCHEMA)
         .option("maxFilesPerTrigger", 1).json(str(WATCH))
         .writeStream.foreachBatch(make_handler(model, args.show, thresh))
         .option("checkpointLocation", str(CKPT))
         .trigger(processingTime="1 second").start())

    try:
        t.join()
        q.processAllAvailable()              # score every file before stopping
    except KeyboardInterrupt:
        STATE["stop"] = True
    q.stop()
    STATE["drained"] = True
    write_state()

    n = max(STATE["n"], 1)
    tp, fp = STATE["cm"][(True, True)], STATE["cm"][(False, True)]
    fn, tn = STATE["cm"][(True, False)], STATE["cm"][(False, False)]
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    print()
    print(rule("═"))
    print(f"{C['B']}  FINAL — {STATE['n']:,} edits in "
          f"{STATE['batches']} micro-batches{C['0']}")
    print(f"  accuracy {100*STATE['correct']/n:6.2f}%   precision "
          f"{100*prec:6.2f}%   recall {100*rec:6.2f}%")
    print(f"  TP {tp}  FP {fp}  FN {fn}  TN {tn}")
    print(rule("═"))
    save_metrics("pf_live_demo", {
        "source": META["source"], "threshold": thresh,
        "edits": STATE["n"], "micro_batches": STATE["batches"],
        "accuracy": STATE["correct"] / n, "precision": prec, "recall": rec,
        "tp": tp, "fp": fp, "fn": fn, "tn": tn})
    if not args.no_serve:
        print(f"  dashboard stays up — Ctrl+C to exit", flush=True)
        try:
            while True:
                time.sleep(3600)
        except KeyboardInterrupt:
            pass
    spark.stop()


if __name__ == "__main__":
    main()
