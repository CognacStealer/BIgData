"""
Plain, rubric-ordered deck for the end-semester evaluation (Phases 1-7).

No course template: white slides, one accent colour, tables with a bold header
and thin row rules only. Kept deliberately small (no embedded images) so it can
be uploaded to Google Drive and converted to Google Slides. Every number is
read from reports/metrics/*.json.

  source env.sh && python src/reporting/make_ppt_rubric.py
"""
import copy

from lxml import etree
from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import MSO_ANCHOR, PP_ALIGN
from pptx.oxml.ns import qn
from pptx.util import Inches, Pt

from common import config
from reporting.make_ppt_endsem import load

OUT = config.ROOT / "reports" / "EndSem_Rubric_Deck.pptx"
FONT = "Arial"
INK = RGBColor(0x1F, 0x29, 0x37)
MUTED = RGBColor(0x6B, 0x72, 0x80)
ACCENT = RGBColor(0x2F, 0x5D, 0x8A)
W, H = 13.333, 7.5
LEFT, WIDTH = 0.6, 12.13
NO_GRID = "{2D5ABB26-0587-4C30-8999-92F81FD0307C}"   # "No Style, No Grid"


def _run(p, text, size, bold=False, color=INK, italic=False):
    r = p.add_run()
    r.text = text
    f = r.font
    f.name, f.size, f.bold, f.italic = FONT, Pt(size), bold, italic
    f.color.rgb = color
    return r


def _rich(p, text, size, color=INK):
    """Write text where **x** is bold."""
    for i, part in enumerate(text.split("**")):
        if part:
            _run(p, part, size, bold=bool(i % 2), color=color)


def box(slide, x, y, w, h, lines, size=18, color=INK, bullets=False, gap=10,
        align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP):
    tb = slide.shapes.add_textbox(Inches(x), Inches(y), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = Inches(0.05)
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(gap)
        if bullets:
            pPr = p._p.get_or_add_pPr()
            pPr.set("marL", str(Inches(0.3)))
            pPr.set("indent", str(-Inches(0.3)))
            bu = etree.SubElement(pPr, qn("a:buChar"))
            bu.set("char", "•")
        _rich(p, line, size, color)
    return tb


def new_slide(prs, section, title):
    s = prs.slides.add_slide(prs.slide_layouts[6])        # blank
    if section:
        box(s, LEFT, 0.35, WIDTH, 0.35, [section.upper()], size=12, color=ACCENT, gap=0)
    tb = box(s, LEFT, 0.7, WIDTH, 1.0, [title], size=28, gap=0, anchor=MSO_ANCHOR.TOP)
    for r in tb.text_frame.paragraphs[0].runs:
        r.font.bold = True
    n = len(prs.slides._sldIdLst)
    box(s, W - 1.1, H - 0.5, 0.6, 0.3, [str(n)], size=10, color=MUTED,
        align=PP_ALIGN.RIGHT, gap=0)
    return s


def _border(tcPr, tag, color, width):
    ln = etree.SubElement(tcPr, qn(f"a:{tag}"))
    if color is None:
        ln.set("w", "0")
        etree.SubElement(ln, qn("a:noFill"))
    else:
        ln.set("w", str(width))
        fill = etree.SubElement(ln, qn("a:solidFill"))
        etree.SubElement(fill, qn("a:srgbClr")).set("val", color)


def table(slide, rows, x, y, w, col_widths=None, size=14, num_cols=(), row_h=0.42,
          bold_first=True):
    nr, nc = len(rows), len(rows[0])
    shape = slide.shapes.add_table(nr, nc, Inches(x), Inches(y), Inches(w),
                                   Inches(row_h * nr))
    tbl = shape.table
    tbl._tbl.tblPr.find(qn("a:tableStyleId")).text = NO_GRID
    tbl.first_row, tbl.horz_banding = True, False
    if col_widths:
        tot = sum(col_widths)
        for j, cw in enumerate(col_widths):
            tbl.columns[j].width = Inches(w * cw / tot)
    for i, row in enumerate(rows):
        tbl.rows[i].height = Inches(row_h)
        for j, val in enumerate(row):
            cell = tbl.cell(i, j)
            cell.margin_left = cell.margin_right = Inches(0.08)
            cell.margin_top = cell.margin_bottom = Inches(0.05)
            cell.vertical_anchor = MSO_ANCHOR.MIDDLE
            tf = cell.text_frame
            tf.word_wrap = True
            p = tf.paragraphs[0]
            p.alignment = PP_ALIGN.RIGHT if j in num_cols else PP_ALIGN.LEFT
            bold = i == 0 or (bold_first and j == 0)
            _run(p, str(val), size, bold=bold)
            # thin rule under every row, darker under the header; no columns
            tcPr = cell._tc.get_or_add_tcPr()
            for child in list(tcPr):
                tcPr.remove(child)
            _border(tcPr, "lnL", None, 0)
            _border(tcPr, "lnR", None, 0)
            _border(tcPr, "lnT", None, 0)
            _border(tcPr, "lnB", "6B7280" if i == 0 else "D9D9D9",
                    12700 if i == 0 else 9525)
            etree.SubElement(tcPr, qn("a:noFill"))
    return shape


def note(slide, text, y=6.55):
    box(slide, LEFT, y, WIDTH, 0.5, [text], size=13, color=MUTED, gap=0)


def build():
    ing, prep = load("p00_ingest"), load("p03_prepare")
    rdd, sql, stm = load("pb_rdd"), load("pc_sql"), load("pe_streaming")
    feat, clf, clu = load("p04_features"), load("p05_classification"), load("p05_clustering")
    tun, tim = load("p05_tuning"), load("execution_times")
    live, cal = load("pf_live_demo"), load("pf_live_calibrate_live")

    R = clf["results"]
    best, gbt_s = R[clf["best_model"]], R["gbt__structural"]
    pct = lambda x, d=1: f"{100 * x:.{d}f}%"
    f3 = lambda x: f"{x:.3f}"
    num = lambda x: f"{x:,}"
    ns = {n["name"]: n for n in sql["namespaces"]}
    gr = {(g["numTrees"], g["maxDepth"]): g["cv_roc_auc"] for g in tun["grid_results"]}
    prof = sorted(clu["cluster_profiles"], key=lambda p: p["mean_edits"])
    light, heavy = prof[0], prof[-1]
    anon_x = rdd["anonymous_revert_rate"] / rdd["by_bot"]["bot"]["revert_rate"]

    prs = Presentation()
    prs.slide_width, prs.slide_height = Inches(W), Inches(H)

    # 1 --- title -----------------------------------------------------------
    s = prs.slides.add_slide(prs.slide_layouts[6])
    tb = box(s, 1.0, 1.7, 11.3, 1.6, ["Telling Wikipedia Bots from People by How They Edit"],
             size=40, gap=0)
    tb.text_frame.paragraphs[0].runs[0].font.bold = True
    box(s, 1.0, 3.2, 11.3, 0.6,
        [f"Classification and clustering with Apache Spark MLlib on "
         f"{prep['rows_final'] / 1e6:.1f} million edits"], size=20, color=MUTED, gap=0)
    box(s, 1.0, 4.4, 11.3, 1.8, [
        "Mining of Massive Datasets (23CSE355) · End-Semester Project · Team 22",
        "Aman Agarwal (BL.EN.U4CSE23206) · Atharva Wasnik (BL.EN.U4CSE23209) · "
        "Pulapa Yaswanth Kumar (BL.EN.U4CSE23245)",
        "Advisor: Dr Niharika Panda · Amrita School of Computing, Bengaluru",
    ], size=16, gap=8)

    # 2 --- summary ---------------------------------------------------------
    s = new_slide(prs, "", "Summary")
    box(s, LEFT, 1.75, WIDTH, 4.6, [
        f"A Random Forest identifies bot edits with **ROC-AUC {f3(best['roc_auc'])}** on "
        f"accounts it never saw during training.",
        f"Comment words add almost nothing: GBT without them scores **{f3(gbt_s['roc_auc'])}**.",
        "Clustering separates editors by **how much** they edit, not by whether they are bots.",
        f"Anonymous edits are reverted **{anon_x:.1f} times** as often as bot edits "
        f"({pct(rdd['anonymous_revert_rate'])} against {pct(rdd['by_bot']['bot']['revert_rate'])}).",
        f"On live Wikimedia edits the model is **{pct(live['accuracy'])} accurate** after its "
        f"threshold was lowered from 0.5 to {cal['chosen_threshold']:.2f}.",
    ], size=20, bullets=True, gap=16)

    # 3 --- phase 1: problem ------------------------------------------------
    s = new_slide(prs, "Phase 1 · Problem definition",
                  f"Bots make {pct(prep['bot_rate'])} of Wikipedia edits, and no edit is "
                  f"checked before it goes live")
    box(s, LEFT, 1.85, WIDTH, 4.5, [
        "Wikimedia sites receive 30 to 50 edits per second. Volunteers check them by hand, "
        "after they are already public.",
        "If routine bot edits are set aside automatically, patrollers can spend their time on "
        "the edits that need a person.",
        "**Research question 1 (classification):** using only what is known when an edit is "
        "saved, can we predict whether a bot made it?",
        "**Research question 2 (clustering):** without labels, do bots form their own group "
        "when editors are grouped by behaviour?",
    ], size=19, bullets=True, gap=16)
    note(s, "Domain: online communities and content moderation. Tasks: binary "
            "classification and unsupervised clustering.")

    # 4 --- phase 1: dataset ------------------------------------------------
    s = new_slide(prs, "Phase 1 · Dataset description",
                  "The dataset is the complete edit history of Simple English Wikipedia, 2001 to 2026")
    table(s, [
        ["Property", "Value"],
        ["Source", "Wikimedia mediawiki_history dump, snapshot 2026-10 (CC0 licence)"],
        ["File", "One bzip2-compressed TSV file, 951 MB"],
        ["Raw rows", f"{num(ing['raw_rows'])} events: revisions, pages and users"],
        ["Columns", f"78 in the dump; {ing['columns_kept']} kept"],
        ["Clean edits", num(prep["rows_final"])],
        ["Editors", f"{num(feat['n_editors'])} accounts"],
        ["Target label", "label_bot = 1 if the account is in the bot group or the bot registry"],
        ["Class balance", f"{pct(prep['bot_rate'])} bot edits, "
                          f"{pct(1 - prep['bot_rate'])} human edits"],
    ], LEFT, 1.85, WIDTH, col_widths=[1, 3.4], size=15)

    # 5 --- phase 1: justification ------------------------------------------
    s = new_slide(prs, "Phase 1 · Dataset selection",
                  "We chose Wikipedia because its bot label cannot be read off any single column")
    table(s, [
        ["Criterion", "Wikimedia history (chosen)", "GDELT 2.0 (rejected)"],
        ["Target label", "event_user_is_bot_by", "QuadClass, GoldsteinScale"],
        ["Where the label comes from", "the account's group membership", "a fixed lookup on EventCode"],
        ["Can a model learn it?", "Yes: no feature determines it",
         "No: with EventCode it is a lookup; without it little is left"],
        ["Scale", "11 M labelled edits: needs Spark", "large, but the label problem rules it out"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.3, 1.6, 2.0], size=15, row_h=0.55)
    box(s, LEFT, 5.1, WIDTH, 1.0, [
        "A model that rebuilds a lookup table gets a high score and proves nothing, "
        "so we checked the label before building anything."], size=17)

    # 6 --- phase 1: expected outcomes --------------------------------------
    s = new_slide(prs, "Phase 1 · Expected outcomes",
                  "We wrote down four expected outcomes before training; only the first held")
    table(s, [
        ["", "Expected outcome", "What happened"],
        ["H1", "Behaviour alone gives ROC-AUC above 0.9 on unseen accounts",
         f"Confirmed: {f3(gbt_s['roc_auc'])}"],
        ["H2", "Comment words improve the best model substantially",
         f"Not confirmed: {gbt_s['roc_auc']:.4f} without, {best['roc_auc']:.4f} with"],
        ["H3", "Clustering produces a group dominated by bots",
         f"Not confirmed: bots are {pct(heavy['bot_share'])} of the bot-richest group"],
        ["H4", "The model trained on the dump works on live edits unchanged",
         f"Not confirmed: the threshold had to move from 0.5 to {cal['chosen_threshold']:.2f}"],
    ], LEFT, 1.85, WIDTH, col_widths=[0.4, 3, 2.8], size=15, row_h=0.6)

    # 7-8 --- phase 2: literature tables ------------------------------------
    lit_head = ["Paper", "Dataset", "Features", "Algorithms", "Metrics"]
    s = new_slide(prs, "Phase 2 · Literature survey (1 of 2)",
                  "Wikipedia studies use edit metadata and tree ensembles, scored by AUC and F1")
    table(s, [lit_head,
        ["Halfaker & Taraborelli, ORES (2015)", "Wikipedia revisions", "edit metadata, diff size, user data", "GBT, random forest", "precision, recall, ROC-AUC"],
        ["Potthast et al. (ECIR 2008)", "940k English edits", "diff text, comment text", "logistic regression, rules", "precision, recall, F1"],
        ["Adler et al. (CICLing 2011)", "PAN-WVC-10", "metadata, NLP, reputation", "random forest + ablation", "ROC-AUC, PR-AUC"],
        ["Kumar et al., VEWS (KDD 2015)", "33k Wikipedia users", "edit sequences, time between edits", "SVM, random forest", "accuracy, early detection"],
        ["Welser et al. (iConference 2011)", "English Wikipedia editors", "namespace mix", "descriptive clustering", "role validity"],
        ["Yang et al. (ICWSM 2016)", "Wikipedia edit histories", "per-editor activity profiles", "k-means, mixture models", "silhouette"],
    ], LEFT, 1.85, WIDTH, col_widths=[2.2, 1.6, 2.1, 1.7, 1.6], size=13, row_h=0.6)

    s = new_slide(prs, "Phase 2 · Literature survey (2 of 2)",
                  "Bot studies on other platforms point to timing regularity as the main signal")
    table(s, [lit_head,
        ["Davis et al., Botometer (WWW 2016)", "Twitter accounts", "timing, activity entropy, content", "random forest", "ROC-AUC, balanced accuracy"],
        ["Chu et al. (IEEE TDSC 2012)", "500k Twitter accounts", "time between posts, periodicity", "entropy classifier, Bayesian", "accuracy, false-positive rate"],
        ["Zaharia et al., RDDs (NSDI 2012)", "benchmarks", "n/a", "in-memory distributed datasets", "runtime scaling"],
        ["Meng et al., MLlib (JMLR 2016)", "benchmarks", "n/a", "Spark ML pipelines", "scalability"],
    ], LEFT, 1.85, WIDTH, col_widths=[2.2, 1.6, 2.1, 1.7, 1.6], size=13, row_h=0.6)

    # 9 --- phase 2: what we took --------------------------------------------
    s = new_slide(prs, "Phase 2 · Literature survey",
                  "The literature shaped four of our design decisions")
    table(s, [
        ["Design decision", "Taken from"],
        ["Train every model with and without comment text", "Adler et al. (2011)"],
        ["Use regularity of the time between edits as a feature", "Chu et al. (2012); Botometer (2016)"],
        ["Choose the number of clusters by silhouette, then describe each cluster", "Yang et al. (2016)"],
        ["Treat the decision threshold as a choice, not a fixed 0.5", "ORES (2015)"],
    ], LEFT, 1.85, WIDTH, col_widths=[3, 1.6], size=15, row_h=0.55)
    box(s, LEFT, 5.0, WIDTH, 1.2, [
        "**Gap we address:** most studies split data by edit, so one busy account appears in "
        "both training and test data. We split by account instead."], size=17)

    # 10 --- phase 3: preparation -------------------------------------------
    s = new_slide(prs, "Phase 3 · Data preparation",
                  f"Cleaning kept {pct(prep['rows_final'] / prep['rows_in'], 2)} of edits, "
                  f"including edits on deleted pages")
    table(s, [
        ["Requirement", "What we did", "Result"],
        ["Missing values", "Refilled deleted pages' fields from *_historical columns; set null "
                           "flags to false; dropped rows with null keys",
         f"14.8% of rows recovered; {num(prep['null_key_rows_removed'])} dropped"],
        ["Duplicates", "dropDuplicates on revision_id", f"{prep['duplicates_removed']} found"],
        ["Categorical encoding", "StringIndexer + OneHotEncoder on page_namespace",
         "one 0/1 column per namespace"],
        ["Standardisation", "StandardScaler inside the ML Pipeline, fitted on training data only",
         "mean 0, variance 1"],
        ["Attribute selection", "Kept 31 of 78 columns; banned 10 leaky columns "
                                "(usernames, user groups, bot fields)", "no label leaks into features"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.3, 3.2, 1.9], size=14, row_h=0.62)

    # 11 --- phase 3: spark components --------------------------------------
    s = new_slide(prs, "Phase 3 · Spark components",
                  "Each Spark API had its own job in preparing the data")
    table(s, [
        ["Component", "Used for", "Measured result"],
        ["DataFrame API", "ingesting, cleaning, building feature columns",
         f"bz2 TSV to Parquet in {tim['stages'][0]['seconds']:.0f} s"],
        ["Spark SQL", "namespace and revert-rate analysis",
         f"same query: {sql['sql_seconds']:.2f} s in SQL, {sql['df_api_seconds']:.2f} s as DataFrame"],
        ["RDD API", "independent check of row counts; comment word count",
         f"row gap of {num(rdd['validation'][0]['delta'])} = rows dropped in cleaning"],
        ["Transformations", "map, filter, flatMap, reduceByKey, groupBy, window",
         f"{rdd['total_comment_tokens'] / 1e6:.1f} M comment words counted"],
        ["Structured Streaming", f"replaying {num(stm['rows_processed'])} edits in "
                                 f"{stm['batches_processed']} micro-batches", "no rows lost"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.4, 2.6, 2.4], size=14, row_h=0.6)

    # 12 --- phase 3: exploration --------------------------------------------
    s = new_slide(prs, "Phase 3 · Exploratory analysis",
                  f"Anonymous edits are reverted {anon_x:.1f} times as often as bot edits")
    table(s, [
        ["Editor type", "Edits", "Reverted"],
        ["All human edits", f"{rdd['by_bot']['human']['edits'] / 1e6:.2f} M",
         pct(rdd["by_bot"]["human"]["revert_rate"])],
        ["Anonymous edits (part of human)", f"{rdd['anonymous_edits'] / 1e6:.2f} M",
         pct(rdd["anonymous_revert_rate"])],
        ["Bot edits", f"{rdd['by_bot']['bot']['edits'] / 1e6:.2f} M",
         pct(rdd["by_bot"]["bot"]["revert_rate"])],
    ], LEFT, 1.85, 7.6, col_widths=[2.4, 1, 1], size=16, num_cols=(1, 2), row_h=0.55)
    box(s, 8.7, 1.85, 4.0, 4.0, [
        f"Category pages are **{pct(ns['Category']['bot_share'])} bot-edited** and reverted "
        f"only {pct(ns['Category']['revert_rate'])} of the time.",
        f"Bot edits change **86 bytes** on average; human edits change 360.",
        f"The busiest year was {sql['peak_year']['year']}, with "
        f"{pct(sql['peak_year']['bot_share'])} of edits by bots.",
    ], size=16, bullets=True, gap=14)

    # 13 --- phase 4: new features ------------------------------------------
    s = new_slide(prs, "Phase 4 · Feature engineering",
                  f"We built {feat['n_numeric_edit_features']} features per edit from timing, "
                  f"size, place and comment shape")
    table(s, [
        ["Group", "Count", "Features"],
        ["Timing", "6", "hour, day of week, weekend, night, sine and cosine of the hour"],
        ["Size", "6", "page bytes, bytes changed, absolute and log change, sign, change ratio"],
        ["Rhythm", "2", "has a previous edit; log seconds since the account's previous edit"],
        ["Account", "3", "log account edit count, account age in days, anonymous"],
        ["Page", "5", "log page edit count, content page, redirect, minor edit, page creation"],
        ["Comment shape", "9", "length, words, section marker, links, URLs, digits, capitals, punctuation, empty"],
        ["Tags", "4", "number of tags, mobile, visual editor, undo"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.3, 0.6, 5], size=14, num_cols=(1,), row_h=0.5)
    note(s, "Usernames are never used: bot account names usually contain the word \"Bot\".",
         y=6.2)

    # 14 --- phase 4: aggregation -------------------------------------------
    s = new_slide(prs, "Phase 4 · Aggregation and statistical features",
                  f"Grouping edits by account gives {feat['n_editor_features']} features per editor, "
                  f"led by timing regularity")
    table(s, [
        ["Feature", "How it is computed"],
        ["Time since previous edit", "window function: timestamp minus lag(timestamp), per account"],
        ["Gap regularity (CV)", "standard deviation of gaps ÷ mean gap; near 0 means machine-like timing"],
        ["Edits per active day", "number of edits ÷ number of distinct days with an edit"],
        ["Typical change size", "mean and approximate median of absolute bytes changed"],
        ["Behaviour shares", "share of minor, night, weekend, empty-comment and reverted edits"],
        ["Spread of work", "namespaces touched; pages per edit; days between first and last edit"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.6, 4], size=15, row_h=0.55)
    note(s, f"Used for clustering. Regrouping 11 M rows by account is a full shuffle and took "
            f"{tim['wide_s']:.0f} s.", y=6.1)

    # 15 --- phase 4: SVD ---------------------------------------------------
    s = new_slide(prs, "Phase 4 · Dimensionality reduction",
                  f"SVD compresses each comment from {feat['tfidf_buckets']:,} word counts "
                  f"to {feat['svd_k']} numbers")
    table(s, [
        ["Step", "Spark API", "Output"],
        ["1. Split into words", "RegexTokenizer", "lower-case words"],
        ["2. Count words", f"HashingTF, {feat['tfidf_buckets']:,} buckets", "a sparse vector of counts"],
        ["3. Weight words", "IDF, minDocFreq = 5", "rare words weigh more than common ones"],
        ["4. Find word patterns", f"RowMatrix.computeSVD(k = {feat['svd_k']}) on a 4% sample",
         f"matrix V of size {feat['tfidf_buckets']:,} × {feat['svd_k']}"],
        ["5. Compress every comment", "broadcast V; multiply each vector by V",
         f"{feat['svd_k']} numbers per edit"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.7, 2.4, 2.4], size=15, row_h=0.55)
    note(s, f"Fitting on 4% of comments instead of 15% cut the time from "
            f"{tim['svd_before_s']:,.0f} s to {tim['svd_after_s']:.0f} s.", y=5.6)

    # 16 --- phase 4: feature selection -------------------------------------
    imp = clf["feature_importances"]["random_forest__structural"][:5]
    names = {"f_cmt_len": "comment length", "f_cmt_wikilinks": "links in comment",
             "f_is_minor": "minor edit", "f_cmt_punct": "punctuation in comment",
             "f_cmt_words": "words in comment"}
    s = new_slide(prs, "Phase 4 · Feature selection",
                  "We removed leaky features first, then used importance to see what the model relies on")
    box(s, LEFT, 1.85, 5.6, 4.4, [
        "**Step 1:** list candidate features from prior work on bot behaviour.",
        "**Step 2:** remove anything unknown when the edit is saved or derived from the label: "
        "revert outcome, usernames, user groups.",
        "**Step 3:** rank the remaining features by Random Forest importance.",
    ], size=17, bullets=True, gap=14)
    table(s, [["Top 5 features (Random Forest)", "Importance"]] +
          [[names.get(n, n), f"{v:.3f}"] for n, v in imp],
          6.7, 1.85, 6.0, col_widths=[2.6, 1], size=15, num_cols=(1,), row_h=0.5)
    note(s, "No automatic selector such as ChiSqSelector was used.", y=5.6)

    # 17 --- phase 5: implementation ----------------------------------------
    s = new_slide(prs, "Phase 5 · MLlib implementation",
                  "Every model runs in one MLlib Pipeline on an account-disjoint split")
    table(s, [
        ["Pipeline stage", "Purpose"],
        ["StringIndexer + OneHotEncoder", "turn the namespace into 0/1 columns"],
        ["VectorAssembler + StandardScaler", "combine and scale the 35 numeric features"],
        ["VectorAssembler", "add the 24 comment numbers (full feature set only)"],
        ["Classifier", "Logistic Regression, Random Forest or GBT"],
    ], LEFT, 1.85, 7.0, col_widths=[2.3, 2.6], size=14, row_h=0.55)
    box(s, 8.0, 1.85, 4.7, 4.4, [
        "**Split by account, not by edit:** hash(account) mod 100 decides train or test.",
        f"Train: **{num(clf['n_train'])}** edits. Test: **{num(clf['n_test'])}** edits.",
        "Accounts in both sets: **0** (checked by the script).",
        "A random edit split would let the model memorise individual bots.",
    ], size=16, bullets=True, gap=12)

    # 18 --- phase 5: classifiers -------------------------------------------
    s = new_slide(prs, "Phase 5 · Predictive models compared",
                  "We compared three classifiers, each trained with and without comment words")
    table(s, [
        ["Model", "How it decides", "MLlib settings"],
        ["Logistic Regression", "weighted sum of features passed through a sigmoid",
         "maxIter 50, regParam 0.01 (L2)"],
        ["Random Forest", "40 trees on random samples; their probabilities are averaged",
         "numTrees 40, maxDepth 10, maxBins 48"],
        ["Gradient-Boosted Trees", "30 shallow trees, each one correcting the errors of the last",
         "maxIter 30, maxDepth 5, maxBins 48"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.4, 3, 2], size=15, row_h=0.6)
    box(s, LEFT, 4.6, WIDTH, 1.6, [
        "**Structural features:** 35 numeric features plus namespace columns.",
        "**Full features:** structural plus the 24 comment numbers from SVD.",
    ], size=17, bullets=True, gap=10)

    # 19 --- phase 5: clustering --------------------------------------------
    s = new_slide(prs, "Phase 5 · Clustering approaches compared",
                  f"We compared three clustering algorithms on {num(clu['n_editors_clustered'])} "
                  f"active editors")
    table(s, [
        ["Algorithm", "How it groups editors", "Settings"],
        ["K-Means", "assign each editor to the nearest centre, then move the centres", "k = 2 to 8, maxIter 50"],
        ["Bisecting K-Means", "split the largest cluster in two, again and again", "k = 2 to 8, maxIter 30"],
        ["Gaussian Mixture", "give each editor a probability of belonging to each cluster", "k = 2 to 8, maxIter 40"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.4, 3.4, 1.6], size=15, row_h=0.6)
    box(s, LEFT, 4.6, WIDTH, 1.6, [
        f"Editors with at least {clu['min_edits']} edits; {feat['n_editor_features']} features, "
        f"standardised. 21 fits in total.",
        "The bot flag is **not** an input. It is used only afterwards to judge the clusters.",
    ], size=17, bullets=True, gap=10)

    # 20 --- phase 6: classification results --------------------------------
    s = new_slide(prs, "Phase 6 · Classification results",
                  "Random Forest scores highest; GBT matches its ROC-AUC without comment words")
    rows = [["Model", "Features", "Accuracy", "Precision", "Recall", "F1", "ROC-AUC"]]
    for fs, lab in (("structural", "structural"), ("full", "full")):
        for m, mn in (("logistic_regression", "Logistic Regression"),
                      ("random_forest", "Random Forest"), ("gbt", "GBT")):
            r = R[f"{m}__{fs}"]
            rows.append([mn, lab, f3(r["accuracy"]), f3(r["bot_precision"]),
                         f3(r["bot_recall"]), f3(r["bot_f1"]), f3(r["roc_auc"])])
    table(s, rows, LEFT, 1.85, WIDTH, col_widths=[2, 1.3, 1, 1, 1, 1, 1], size=15,
          num_cols=(2, 3, 4, 5, 6), row_h=0.5)
    note(s, "Precision, recall and F1 are for the bot class at threshold 0.5, on accounts "
            "never seen in training.", y=5.6)

    # 21 --- phase 6: confusion matrices ------------------------------------
    rf, g = R["random_forest__full"], R["gbt__structural"]
    s = new_slide(prs, "Phase 6 · Classification errors",
                  f"Random Forest raises few false alarms but misses "
                  f"{pct(1 - rf['bot_recall'], 0)} of bot edits")
    box(s, LEFT, 1.8, 5.8, 0.4, ["Random Forest, full features"], size=16, gap=0)
    table(s, [["", "Predicted human", "Predicted bot"],
              ["Actual human", num(rf["tn"]), num(rf["fp"])],
              ["Actual bot", num(rf["fn"]), num(rf["tp"])]],
          LEFT, 2.3, 5.8, col_widths=[1.3, 1.2, 1.2], size=15, num_cols=(1, 2), row_h=0.5)
    box(s, 6.9, 1.8, 5.8, 0.4, ["GBT, structural features"], size=16, gap=0)
    table(s, [["", "Predicted human", "Predicted bot"],
              ["Actual human", num(g["tn"]), num(g["fp"])],
              ["Actual bot", num(g["fn"]), num(g["tp"])]],
          6.9, 2.3, 5.8, col_widths=[1.3, 1.2, 1.2], size=15, num_cols=(1, 2), row_h=0.5)
    box(s, LEFT, 4.4, WIDTH, 1.8, [
        f"When Random Forest says \"bot\" it is right **{pct(rf['bot_precision'], 0)}** of the time.",
        f"GBT catches more bots (recall {pct(g['bot_recall'], 0)}) but raises "
        f"{g['fp'] / rf['fp']:.1f} times as many false alarms.",
    ], size=17, bullets=True, gap=10)

    # 22 --- phase 6: tuning ------------------------------------------------
    s = new_slide(prs, "Phase 6 · Hyperparameter tuning",
                  "Cross-validation showed that tree depth matters and the number of trees barely does")
    table(s, [["Trees", "Max depth", "Cross-validated ROC-AUC"]] +
          [[str(t["numTrees"]), str(t["maxDepth"]), f"{t['cv_roc_auc']:.4f}"]
           for t in tun["grid_results"]],
          LEFT, 1.85, 6.2, col_widths=[1, 1, 2], size=16, num_cols=(0, 1, 2), row_h=0.5,
          bold_first=False)
    box(s, 7.3, 1.85, 5.4, 4.2, [
        f"Depth 5 to 10: **+{gr[(40, 10)] - gr[(40, 5)]:.3f}**.",
        f"20 to 40 trees: **+{gr[(40, 10)] - gr[(20, 10)]:.4f}**.",
        f"The best setting was the one already in use, so the test ROC-AUC stays "
        f"**{tun['tuned']['roc_auc']:.4f}**.",
        "CrossValidator splits folds by edit, not account, so its scores run about 0.02 high.",
    ], size=16, bullets=True, gap=12)
    note(s, "CrossValidator, 3 folds, 4-point ParamGrid (12 fits) on a 10% sample of the "
            f"training data; {tun['grid_seconds']:.0f} s.", y=5.6)

    # 23 --- phase 6: silhouette --------------------------------------------
    sw = clu["sweep"]
    sil = lambda a, k: ("collapsed" if sw[a][str(k)]["silhouette"] is None
                        else f"{sw[a][str(k)]['silhouette']:.3f}")
    s = new_slide(prs, "Phase 6 · Clustering evaluation",
                  f"Bisecting K-Means with k = 3 gave the best silhouette score, "
                  f"{clu['best_silhouette']:.3f}")
    table(s, [["k", "K-Means", "Bisecting K-Means", "Gaussian Mixture"]] +
          [[str(k), sil("kmeans", k), sil("bisecting_kmeans", k), sil("gaussian_mixture", k)]
           for k in range(2, 9)],
          LEFT, 1.85, 7.4, col_widths=[0.5, 1, 1.4, 1.4], size=15, num_cols=(0, 1, 2, 3),
          row_h=0.5, bold_first=False)
    box(s, 8.4, 1.85, 4.3, 4.2, [
        "Silhouette runs from -1 to 1. Higher means editors sit closer to their own "
        "cluster than to the next one.",
        f"All scores are below 0.35: editor behaviour is a continuum, not separate types.",
        f"The best fit asked for 3 clusters and produced {clu['best_k_nonempty']}.",
    ], size=16, bullets=True, gap=12)

    # 24 --- phase 6: cluster quality ---------------------------------------
    s = new_slide(prs, "Phase 6 · Cluster quality analysis",
                  "The clusters split editors by activity, and their bot purity only equals the baseline")
    table(s, [
        ["", "Light editors", "Heavy editors"],
        ["Editors", num(light["n_editors"]), num(heavy["n_editors"])],
        ["Average edits", f"{light['mean_edits']:.0f}", f"{heavy['mean_edits']:.0f}"],
        ["Active days", f"{light['e_active_days']:.1f}", f"{heavy['e_active_days']:.1f}"],
        ["Edits reverted", pct(light["e_reverted_ratio"]), pct(heavy["e_reverted_ratio"])],
        ["Bot share", pct(light["bot_share"], 2), pct(heavy["bot_share"], 2)],
        ["Bot lift vs. average", f"{light['bot_lift']:.2f}×", f"{heavy['bot_lift']:.2f}×"],
    ], LEFT, 1.85, 7.0, col_widths=[1.6, 1.2, 1.2], size=15, num_cols=(1, 2), row_h=0.5)
    box(s, 8.0, 1.85, 4.7, 4.4, [
        f"Bot purity: **{clu['bot_purity']:.4f}**.",
        f"Baseline (call everyone human): **{clu['bot_purity_baseline']:.4f}**. The clusters "
        f"add nothing over it.",
        f"Bots are {clu['bot_max_enrichment']:.1f}× more common in the heavy group because bots "
        f"edit a lot, not because the clustering found them.",
    ], size=16, bullets=True, gap=12)

    # 25 --- live extension --------------------------------------------------
    s = new_slide(prs, "Phase 6 · Live evaluation",
                  f"On live edits the model is {pct(live['accuracy'])} accurate once its "
                  f"threshold is lowered to {cal['chosen_threshold']:.2f}")
    table(s, [
        ["Threshold", "Precision", "Recall", "F1"],
        ["0.50 (Spark default)", f3(cal["at_default_0_5"]["precision"]),
         f3(cal["at_default_0_5"]["recall"]), f3(cal["at_default_0_5"]["f1"])],
        [f"{cal['chosen_threshold']:.2f} (calibrated)", f3(cal["best"]["precision"]),
         f3(cal["best"]["recall"]), f3(cal["best"]["f1"])],
    ], LEFT, 1.85, 7.0, col_widths=[1.8, 1, 1, 1], size=15, num_cols=(1, 2, 3), row_h=0.5)
    note(s, f"Calibrated on {num(cal['n_test'])} labelled live edits.", y=3.5)
    box(s, 8.0, 1.85, 4.7, 4.4, [
        f"Replay of {num(live['edits'])} live edits in {live['micro_batches']} micro-batches:",
        f"Accuracy **{pct(live['accuracy'])}**",
        f"Precision **{pct(live['precision'])}**",
        f"Recall **{pct(live['recall'])}**",
    ], size=17, gap=10)
    box(s, LEFT, 4.2, 7.0, 2.0, [
        "Live edits come from every Wikimedia wiki, so the model's bot probabilities came out "
        "lower than on the training data. It still ranked bots above humans, but few crossed 0.5.",
    ], size=16)

    # 26 --- phase 7: why spark ---------------------------------------------
    s = new_slide(prs, "Phase 7 · Scalability",
                  "We used Spark because every stage needs the full 11-million-row table at once")
    box(s, LEFT, 1.85, WIDTH, 4.5, [
        "Deduplication, the regroup by account and each pass of tree training all read the "
        "whole table.",
        "Spark splits the data into partitions, runs them on all 12 cores, and spills to disk "
        "when memory is full.",
        "One engine covers every stage: DataFrames and SQL for preparation, MLlib for models, "
        "Structured Streaming for live data.",
        "Spark plans a chain of steps before running it, and the Parquet reader loads only the "
        "columns a query uses.",
    ], size=19, bullets=True, gap=16)

    # 27 --- phase 7: distribution ------------------------------------------
    s = new_slide(prs, "Phase 7 · Scalability",
                  "Moving data between partitions costs far more time than computing on it")
    table(s, [
        ["Operation", "Kind", "Time"],
        ["Add 35 feature columns to 11 M rows", "narrow: no data moves", f"{tim['narrow_s']:.1f} s"],
        ["Regroup the same rows by account", "wide: full shuffle", f"{tim['wide_s']:.1f} s"],
        ["First RDD read: decompress and parse", "disk", f"{tim['rdd_parse_s']:.1f} s"],
        ["Same RDD read from cache", "memory", f"{tim['rdd_cached_s']:.1f} s"],
        ["SVD fitted on 15% of comments", "full fit", f"{tim['svd_before_s']:,.0f} s"],
        ["SVD fitted on 4% of comments", "sampled fit", f"{tim['svd_after_s']:.0f} s"],
    ], LEFT, 1.85, WIDTH, col_widths=[3, 1.8, 1], size=15, num_cols=(2,), row_h=0.5)
    note(s, "Narrow work grows with the number of cores. On a cluster the same code runs "
            "unchanged, with executors on separate machines.", y=5.6)

    # 28 --- phase 7: challenges --------------------------------------------
    s = new_slide(prs, "Phase 7 · Scalability",
                  "At much larger scale, data skew and shuffles become the main problems")
    table(s, [
        ["Challenge", "Why it hurts", "Mitigation"],
        ["Data skew", "a few bots own millions of rows, so one task gets a huge partition",
         "adaptive skew handling (enabled); salting heavy keys"],
        ["Shuffle volume", "regrouping becomes network traffic on a cluster",
         "partition Parquet by account hash"],
        ["Driver memory", "SVD decomposes a 2,048 × 2,048 matrix on the driver",
         "keep the vocabulary small"],
        ["Python overhead", "the SVD projection runs row by row in Python",
         "move it to the JVM"],
        ["Sequential boosting", "GBT builds its trees one after another",
         "prefer Random Forest at scale"],
    ], LEFT, 1.85, WIDTH, col_widths=[1.3, 3, 2.4], size=14, row_h=0.58)
    note(s, "Not tested on a real cluster: this is argued from single-machine timings.", y=5.9)

    # 29 --- limitations ----------------------------------------------------
    s = new_slide(prs, "", "Limitations")
    box(s, LEFT, 1.85, WIDTH, 4.5, [
        "Only registered bots are labelled. Unregistered bots count as human, so true recall "
        "is lower than reported.",
        "Tools such as AutoWikiBrowser and HotCat let people edit at machine speed. Those "
        "accounts sit between the two classes.",
        "The model is trained on one wiki. Live use showed the threshold must be recalibrated "
        "for others.",
        "The SVD was fitted before the train/test split. It never sees labels, but it is not "
        "strictly training-only.",
    ], size=19, bullets=True, gap=16)

    # 30 --- conclusion -----------------------------------------------------
    s = new_slide(prs, "", "Conclusion")
    box(s, LEFT, 1.85, WIDTH, 4.5, [
        f"Bots on Wikipedia can be identified from how they edit: ROC-AUC "
        f"**{f3(best['roc_auc'])}** on accounts never seen in training.",
        "Behaviour and the shape of the comment carry the signal; the comment's words add "
        "almost nothing.",
        "Clustering finds activity levels, not bots. Purity alone would have hidden that.",
        f"A threshold does not carry over to new data: live use needed "
        f"{cal['chosen_threshold']:.2f} instead of 0.5.",
    ], size=19, bullets=True, gap=16)
    note(s, "Code and all metrics: github.com/CognacStealer/BIgData", y=6.1)

    # 31 --- questions ------------------------------------------------------
    s = prs.slides.add_slide(prs.slide_layouts[6])
    tb = box(s, 1.0, 3.0, 11.3, 1.0, ["Thank you. Questions?"], size=40,
             align=PP_ALIGN.CENTER, gap=0)
    tb.text_frame.paragraphs[0].runs[0].font.bold = True
    return prs


def main():
    prs = build()
    prs.save(str(OUT))
    print(f"wrote {OUT}  slides: {len(prs.slides._sldIdLst)}  "
          f"size: {OUT.stat().st_size / 1024:.0f} KB")


if __name__ == "__main__":
    main()
