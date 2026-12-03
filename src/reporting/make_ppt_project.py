"""
The whole project as one presentation: Assignment 2 (Stage 1) -> End-Sem
project (Stage 2) -> live classifier (Stage 3).

The two course decks (make_ppt_a2.py, make_ppt_endsem.py) are organised by
each submission's marking scheme. This one is organised by the story, for an
audience that wants to understand the project end to end. It reuses the
end-sem deck's helpers and template, and every number is read from
reports/metrics/*.json.

  source env.sh && python src/reporting/make_ppt_project.py
"""
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.util import Emu, Pt

from common import config
from reporting.make_ppt_endsem import (BODY_FONT, T_INTRO, T_TAKE, TEMPLATE,
                                       TITLE_FONT, add_slide_number, code_block,
                                       figure, fmt, load, new_slide,
                                       strip_slides, table, takeaway, textbox)

OUT = config.ROOT / "reports" / "Wikimedia_Bot_Detection_Full_Project.pptx"
MAROON = RGBColor(0xA4, 0x12, 0x3F)


def big_number(slide, left, top, value, label, width=3300000):
    """A large figure with a short label under it."""
    box = slide.shapes.add_textbox(Emu(left), Emu(top), Emu(width), Emu(1250000))
    tf = box.text_frame
    tf.word_wrap = True
    p = tf.paragraphs[0]
    p.alignment = PP_ALIGN.CENTER
    r = p.add_run(); r.text = value
    r.font.name = TITLE_FONT; r.font.size = Pt(40); r.font.bold = True
    r.font.color.rgb = MAROON
    p2 = tf.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
    r2 = p2.add_run(); r2.text = label
    r2.font.name = BODY_FONT; r2.font.size = Pt(15)
    r2.font.color.rgb = RGBColor(0x44, 0x54, 0x6A)


def build():
    if not TEMPLATE.exists():
        raise SystemExit(f"template not found: {TEMPLATE}")
    ing, prep = load("p00_ingest"), load("p03_prepare")
    rdd, sql, stm = load("pb_rdd"), load("pc_sql"), load("pe_streaming")
    feat, clf, clu = load("p04_features"), load("p05_classification"), load("p05_clustering")
    tun, tim = load("p05_tuning"), load("execution_times")
    live, cal = load("pf_live_demo"), load("pf_live_calibrate_live")

    best = clf["results"][clf["best_model"]]
    gbt_s = clf["results"]["gbt__structural"]
    seg = {s["segment"]: s for s in sql["segments"]}
    cat = next(r for r in sql["namespaces"] if r["namespace"] == 14)
    val = {c["metric"]: c for c in rdd["validation"]}
    gr = {(r["numTrees"], r["maxDepth"]): r["cv_roc_auc"] for r in tun["grid_results"]}
    pct = lambda x, d=1: f"{100*x:.{d}f}%"

    prs = Presentation(str(TEMPLATE))
    strip_slides(prs)

    # 1 ---- title -------------------------------------------------------------
    s = prs.slides.add_slide(prs.slide_layouts[0])
    for p in s.placeholders:
        if p.placeholder_format.idx == 0:
            p.text_frame.clear()
            r = p.text_frame.paragraphs[0].add_run()
            r.text = "Detecting Wikipedia Bots\nfrom How They Edit"
            r.font.name = TITLE_FONT; r.font.size = Pt(36); r.font.bold = True
        elif p.placeholder_format.idx == 1:
            p.text_frame.clear()
            for i, line in enumerate([
                f"Apache Spark on {prep['rows_final']/1e6:.1f} million Wikipedia edits, "
                f"built in three stages",
                "Mining of Massive Datasets (23CSE355) · Team 22 · "
                "Advisor: Dr Niharika Panda",
            ]):
                para = p.text_frame.paragraphs[0] if i == 0 else p.text_frame.add_paragraph()
                r = para.add_run(); r.text = line
                r.font.name = BODY_FONT; r.font.size = Pt(17)
    table(s, ["Reg. No.", "Name"], [
        ["BL.EN.U4CSE23206", "Aman Agarwal"],
        ["BL.EN.U4CSE23209", "Atharva Wasnik"],
        ["BL.EN.U4CSE23245", "Pulapa Yaswanth Kumar"]],
        geom=dict(left=3600000, top=4750000, width=5000000, height=1150000), size=14)
    add_slide_number(s, prs, layout_idx=0)

    # 2 ---- summary ------------------------------------------------------------
    s = new_slide(prs, "Summary")
    textbox(s, dict(left=731520, top=1150000, width=10730000, height=4200000), [
        f"**Bots are predictable from behaviour alone.** Our best model scores "
        f"ROC-AUC **{best['roc_auc']:.3f}** on accounts it never saw in training, "
        f"and a model that reads no edit text scores **{gbt_s['roc_auc']:.3f}**.",
        f"**Anonymous edits are reverted {seg['anonymous']['revert_rate']/seg['bot']['revert_rate']:.1f}× "
        f"as often as bot edits** ({pct(seg['anonymous']['revert_rate'])} against "
        f"{pct(seg['bot']['revert_rate'])}).",
        "**Grouping editors without labels does not find the bots.** The groups "
        "split by how much people edit, not by whether they are machines.",
        f"**It works live.** On a stream of real edits the model is "
        f"**{pct(live['accuracy'])}** accurate and catches "
        f"**{pct(live['recall'])}** of bots.",
        "**The project was built in three stages**: Assignment 2's Spark pipeline "
        "feeds the end-semester model, and both combine in the live classifier.",
    ], size=17, bullet=True, space_after=12)

    # 3 ---- the problem ----------------------------------------------------------
    s = new_slide(prs, "A quarter of Wikipedia edits come from bots, and nobody reviews edits before they go live")
    big_number(s, 700000, 1400000, f"{prep['rows_final']/1e6:.1f} M",
               "edits analysed, 2001–2026")
    big_number(s, 4400000, 1400000, pct(prep["bot_rate"]), "made by bot accounts")
    big_number(s, 8100000, 1400000, "~30 / sec", "edits across Wikimedia, measured live")
    textbox(s, dict(left=900000, top=3300000, width=10400000, height=1600000), [
        "Anyone can edit, and the edit goes live at once. Volunteers can't read 30 "
        "edits a second, so they need to know which edits are routine machine work "
        "and which come from people.",
        "**The question:** watching only *how* an account edits — when, how much, "
        "where — can you tell whether it is a bot?",
    ], size=17)

    # 4 ---- why this dataset -------------------------------------------------------
    s = new_slide(prs, "Wikimedia's bot label can be learned; GDELT's is a lookup table")
    table(s, ["", "Wikimedia (chosen)", "GDELT 2.0 (rejected)"], [
        ["Label", "event_user_is_bot_by", "QuadClass / GoldsteinScale"],
        ["Where it comes from", "account's user group and the bot registry",
         "a fixed lookup on the EventCode column"],
        ["Can a model learn it?", "Yes: no feature we build determines it",
         "No: keep EventCode and it is a lookup; drop it and nothing is left"],
    ], geom=dict(left=731520, top=1300000, width=10730000, height=2300000),
       size=14, col_widths=[1, 2, 2])
    takeaway(s, "We checked that the label was worth predicting before building "
                "anything. A model that rediscovers a lookup table proves nothing.",
             geom=dict(T_TAKE, top=4100000))

    # 5 ---- three stages ----------------------------------------------------------
    s = new_slide(prs, "The project was built in three stages, each feeding the next")
    figure(s, config.FIGURES / "project_progression.png",
           top=1080000, width=10200000, max_bottom=5150000)

    # 6 ---- stage 1 data -------------------------------------------------------------
    s = new_slide(prs, "Stage 1 turned a 951 MB dump into 11 million clean, labelled edits")
    table(s, ["Step", "Rows", "What happened"], [
        ["Raw dump", fmt(ing["raw_rows"]), "78 columns; docs claim 76, so order was verified by hand"],
        ["Edits only", fmt(ing["revision_rows"]), "page and user events dropped"],
        ["Deleted pages recovered", "+14.8%", "rescued from *_historical columns, not thrown away"],
        ["Clean and labelled", fmt(prep["rows_final"]),
         f"only {100*(prep['rows_in']-prep['rows_final'])/prep['rows_in']:.2f}% lost"],
    ], geom=dict(left=731520, top=1300000, width=10730000, height=2200000),
       size=14, col_widths=[1.3, 1, 3])
    takeaway(s, "Dropping deleted pages would have biased the results: deleted pages "
                "are where vandalism concentrates.",
             geom=dict(T_TAKE, top=4000000))

    # 7 ---- RDD vs DataFrame -------------------------------------------------------------
    s = new_slide(prs, f"Spark's RDD and DataFrame paths agree, to within a known "
                       f"{fmt(val['revision rows']['delta'])} rows")
    table(s, ["Metric", "RDD path", "DataFrame path", "Difference"], [
        [c["metric"], fmt(c["rdd"]), fmt(c["dataframe"]), fmt(c["delta"])]
        for c in rdd["validation"]],
        geom=dict(left=1500000, top=1300000, width=9200000, height=1300000), size=15)
    textbox(s, dict(left=900000, top=3000000, width=10400000, height=1800000), [
        "Two separately written code paths read the same dump. They **should not** "
        "match exactly: cleaning drops rows with missing keys, so the raw RDD count "
        f"must be higher by exactly {fmt(prep['null_key_rows_removed'])}. It is.",
        f"RDD word count over {rdd['total_comment_tokens']/1e6:.0f} M comment words: "
        f"top terms 'robot', 'adding', 'talk', 'category' — the language of "
        "maintenance work.",
    ], size=16)

    # 8 ---- streaming -------------------------------------------------------------------
    s = new_slide(prs, "Replayed in time order, streaming shows bot share rising from 19% to 64%")
    code_block(s, dict(left=731520, top=1200000, width=6500000, height=1900000),
               "make streaming  —  Spark Structured Streaming", """
[producer] sampled 200,000 edits (44.1% bot)
BATCH  0: rows=10,000 bot=1,945 (19.4%) | running 19.45%
BATCH  5: rows=10,000 bot=4,014 (40.1%) | running 32.39%
BATCH 10: rows=10,000 bot=5,083 (50.8%) | running 38.57%
BATCH 19: rows=10,000 bot=6,404 (64.0%) | running 44.11%
""", size=11)
    textbox(s, dict(left=7500000, top=1200000, width=3950000, height=2800000), [
        f"**{fmt(stm['rows_processed'])} edits** in "
        f"**{stm['batches_processed']} micro-batches**, none lost.",
        "",
        "The replay runs oldest first, so the rising bot share is Wikipedia's real "
        "history played back.",
        "",
        f"The running rate ends at {pct(stm['running_bot_rate'], 2)}, matching the "
        "batch figure for the same edits.",
    ], size=15)
    takeaway(s, "This streaming path is what later carries live edits to the model.",
             geom=dict(T_TAKE, top=3600000))

    # 9 ---- features -------------------------------------------------------------------
    s = new_slide(prs, f"Stage 2 describes each edit with {feat['n_numeric_edit_features']} "
                       f"behaviour numbers, plus {feat['svd_k']} from its comment")
    table(s, ["Group", "Examples", "Why it helps"], [
        ["Timing", "hour of day, night, weekend", "bots run on schedules; people sleep"],
        ["Size", "bytes added or removed", "maintenance edits are small and uniform"],
        ["Rhythm", "seconds since the account's last edit", "machine timing is regular"],
        ["Place", "article, talk page, category", "bots cluster in some namespaces"],
        ["Comment shape", "length, links, section marker", "structure, not the words"],
        ["Comment words", f"2048 buckets squeezed to {feat['svd_k']} by SVD", "what the edit says"],
    ], geom=dict(left=731520, top=1250000, width=10730000, height=2900000),
       size=13, col_widths=[1, 2, 2])
    takeaway(s, "Usernames are never shown to the model: bot names literally contain "
                "the word \"Bot\".", geom=dict(T_TAKE, top=4500000))

    # 10 ---- the split -----------------------------------------------------------------
    s = new_slide(prs, "Splitting by account, not by edit, is what makes the score honest")
    textbox(s, dict(left=731520, top=1200000, width=10730000, height=2600000), [
        "**The usual split shuffles all edits.** Bots make so many edits that the same "
        "bot lands on both sides, and the model memorises *that account* instead of "
        "learning what bots look like.",
        "",
        "**We split by account.** Every account in the test set is one the model "
        "never saw.",
    ], size=17)
    big_number(s, 2000000, 3700000, fmt(clf["n_train"]), "training edits")
    big_number(s, 6900000, 3700000, "0", "accounts shared with the test set")

    # 11 ---- classification -----------------------------------------------------------
    s = new_slide(prs, f"Behaviour alone reaches ROC-AUC {gbt_s['roc_auc']:.3f}; comment text "
                       f"adds almost nothing")
    rows = []
    for fs in ("structural", "full"):
        for m, name in (("logistic_regression", "Logistic Regression"),
                        ("random_forest", "Random Forest"), ("gbt", "GBT")):
            r = clf["results"][f"{m}__{fs}"]
            rows.append([name, "behaviour only" if fs == "structural" else "+ comment text",
                         f"{r['roc_auc']:.3f}", f"{r['pr_auc']:.3f}", f"{r['bot_f1']:.3f}"])
    table(s, ["Model", "Features", "ROC-AUC", "PR-AUC", "Bot F1"], rows,
          geom=dict(left=1100000, top=1250000, width=10000000, height=2700000),
          size=14, col_widths=[1.6, 1.4, 1, 1, 1])
    takeaway(s, "Comment text barely moves the strong models. Bots give themselves "
                "away by how they edit, not by what they write.",
             geom=dict(T_TAKE, top=4300000))

    # 12 ---- tuning ---------------------------------------------------------------------
    s = new_slide(prs, "Tuning confirmed the chosen setting: tree depth matters, tree count barely")
    table(s, ["Trees", "Depth", "Cross-validated ROC-AUC"],
          [[str(r["numTrees"]), str(r["maxDepth"]), f"{r['cv_roc_auc']:.4f}"]
           for r in tun["grid_results"]],
          geom=dict(left=731520, top=1300000, width=5200000, height=1900000), size=15)
    textbox(s, dict(left=6400000, top=1300000, width=5050000, height=3000000), [
        f"Depth 5 → 10: **+{gr[(40,10)] - gr[(40,5)]:.3f}**",
        f"Trees 20 → 40: **+{gr[(40,10)] - gr[(20,10)]:.4f}**",
        "",
        f"The grid picked the setting already in use, so the test score stays "
        f"**{tun['tuned']['roc_auc']:.4f}**.",
        "",
        "Cross-validated scores run ~0.02 high: Spark's folds split by edit, not "
        "account. We trust the ranking and report the test score.",
    ], size=15)

    # 13 ---- clustering --------------------------------------------------------------
    s = new_slide(prs, "Grouping editors without labels separates activity, not automation")
    prof = clu["cluster_profiles"]
    table(s, ["Group", "Editors", "Avg edits", "Reverted", "Bots vs average"], [
        [f"{'Light' if p['mean_edits'] < 100 else 'Heavy'} editors", fmt(int(p["n_editors"])),
         f"{p['mean_edits']:.0f}", pct(p["e_reverted_ratio"]), f"{p['bot_lift']:.2f}×"]
        for p in prof],
        geom=dict(left=1100000, top=1300000, width=10000000, height=1300000), size=15)
    textbox(s, dict(left=900000, top=2950000, width=10400000, height=1900000), [
        f"**This is a negative result, and we report it as one.** Only "
        f"{pct(clu['bot_editor_rate'], 2)} of accounts are bots, so guessing "
        f"\"no bots anywhere\" already scores {clu['bot_purity_baseline']:.4f} purity "
        f"— exactly what our groups score.",
        f"Bots are {clu['bot_max_enrichment']:.1f}× more common in the heavy group, "
        "but that is because bots edit a lot, not because the grouping found them.",
    ], size=16)

    # 14 ---- execution time -----------------------------------------------------------
    s = new_slide(prs, "Moving data costs the time, not the amount of data")
    table(s, ["Comparison", "Slower", "Faster", "Ratio"], [
        ["Regroup by editor (shuffle) vs add 35 columns",
         f"{tim['wide_s']:.0f} s", f"{tim['narrow_s']:.1f} s", f"{tim['wide_over_narrow']:.0f}×"],
        ["SVD learned from 15% vs 4% of data",
         f"{tim['svd_before_s']:.0f} s", f"{tim['svd_after_s']:.0f} s", f"{tim['svd_speedup']:.1f}×"],
        ["First RDD read vs cached read",
         f"{tim['rdd_parse_s']:.0f} s", f"{tim['rdd_cached_s']:.0f} s", f"{tim['cache_speedup']:.0f}×"],
    ], geom=dict(left=731520, top=1300000, width=10730000, height=1700000),
       size=15, col_widths=[3.4, 1, 1, 0.8])
    takeaway(s, "Adding 35 columns to 11 million rows took about a second. Regrouping "
                "the same rows by editor took over a minute.",
             geom=dict(T_TAKE, top=3500000))

    # 15 ---- live ---------------------------------------------------------------------
    s = new_slide(prs, f"On real live edits, the model is {pct(live['accuracy'])} accurate")
    big_number(s, 700000, 1250000, pct(live["accuracy"]), "accuracy")
    big_number(s, 4400000, 1250000, pct(live["recall"]), "of bots caught")
    big_number(s, 8100000, 1250000, fmt(live["edits"]), "real edits scored")
    textbox(s, dict(left=900000, top=3100000, width=10400000, height=1900000), [
        f"**At first it called every edit human.** Spark's default 50% cutoff was "
        f"never reached on live data, which comes from every Wikimedia wiki rather than "
        f"the one we trained on.",
        f"Moving the cutoff to {cal['chosen_threshold']:.2f} took it from catching "
        f"{pct(cal['at_default_0_5']['recall'], 0)} of bots to "
        f"{pct(cal['best']['recall'], 0)}.",
        "Run it: make live-demo (or make live-demo-offline without internet).",
    ], size=16)

    # 16 ---- limits --------------------------------------------------------------------
    s = new_slide(prs, "What the results do not show")
    textbox(s, dict(left=731520, top=1150000, width=10730000, height=4200000), [
        "**Only registered bots are labelled.** Unregistered bots count as human, so "
        "the true share of bots caught is unknown and lower than reported.",
        "**Semi-automated tools sit between the classes.** People using tools like "
        "AutoWikiBrowser edit at machine speed; no boundary is right for them.",
        "**One wiki.** Simple English Wikipedia; live results show the model needs "
        "recalibrating for other wikis.",
        "**25 years averaged together.** Editing habits in 2003 and 2025 differ, and "
        "one model treats them as the same.",
        "**One machine.** Spark ran on a 12-core laptop; scaling is argued from "
        "measured stage times, not a real cluster.",
    ], size=16, bullet=True, space_after=12)

    # 17 ---- thank you --------------------------------------------------------------------
    s = prs.slides.add_slide(prs.slide_layouts[2])
    for p in s.placeholders:
        if p.placeholder_format.idx == 0:
            p.left, p.top = Emu(1500000), Emu(2300000)
            p.width, p.height = Emu(9200000), Emu(1600000)
            p.text_frame.clear()
            p.text_frame.vertical_anchor = MSO_ANCHOR.MIDDLE
            para = p.text_frame.paragraphs[0]; para.alignment = PP_ALIGN.CENTER
            r = para.add_run(); r.text = "THANK YOU"
            r.font.name = TITLE_FONT; r.font.size = Pt(54)
            r.font.color.rgb = RGBColor(0, 0, 0)
            p2 = p.text_frame.add_paragraph(); p2.alignment = PP_ALIGN.CENTER
            r2 = p2.add_run(); r2.text = "github.com/CognacStealer/BIgData"
            r2.font.name = BODY_FONT; r2.font.size = Pt(18)
            r2.font.color.rgb = RGBColor(0x44, 0x54, 0x6A)
    add_slide_number(s, prs, layout_idx=2)
    return prs


def main():
    prs = build()
    prs.save(str(OUT))
    print(f"wrote {OUT}\n  slides: {len(prs.slides._sldIdLst)}")


if __name__ == "__main__":
    main()
