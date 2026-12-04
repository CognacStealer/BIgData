"""
Terminal-style screenshots of the real pipeline output, for the slides.

Each image is an excerpt of an actual run log in logs/ (cleaned of Spark
progress bars and absolute paths). The excerpts are also written to
reports/console/*.txt, so the images can be regenerated after logs/ is gone.
The live-demo excerpt keeps its ANSI colours.

  source env.sh && python src/reporting/make_output_images.py
"""
import re

from PIL import Image, ImageDraw, ImageFont

from common import config

LOGS = config.ROOT / "logs"
TXT = config.ROOT / "reports" / "console"
OUT = config.FIGURES
FONT = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf"
FONT_B = "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf"
BG, FG = (30, 30, 30), (212, 212, 212)
ANSI = {"90": (128, 128, 128), "91": (241, 76, 76), "92": (35, 209, 139),
        "93": (245, 245, 67), "94": (59, 142, 234)}

PROGRESS = re.compile(r"\[Stage \d+:[^\]]*\]\s*")
NOISE = ("To adjust logging level", "WARN", "INFO ", "done in -")


def clean(text):
    out = []
    for line in text.replace("\r", "\n").splitlines():
        had_text = bool(line.strip())
        line = PROGRESS.sub("", line).rstrip()
        if had_text and not line:           # the line was only a progress bar
            continue
        line = line.replace(str(config.ROOT) + "/", "")
        if any(n in line for n in NOISE) or line.lstrip().startswith("at "):
            continue
        if not line and out and out[-1].endswith("] start"):
            continue                        # gap left where a progress bar sat
        if line or (out and out[-1]):       # collapse runs of blank lines
            out.append(line)
    return out


def block(lines, start, end=None, include_end=True):
    """Lines from the first containing `start` to the first after it containing `end`."""
    i = next(k for k, l in enumerate(lines) if start in l)
    if i and lines[i - 1].startswith("===="):
        i -= 1                              # keep the banner rule above a title
    if end is None:
        return lines[i:]
    j = next(k for k in range(i + 1, len(lines)) if end in lines[k])
    return lines[i:j + (1 if include_end else 0)]


def excerpts():
    """name -> list of lines, taken from the run logs."""
    full = clean((LOGS / "full.log").read_text())
    run_all = clean((LOGS / "run_all.log").read_text())
    ex = {}
    ex["out_ingest"] = block(run_all, "PHASE 0", "p00_ingest.json")
    ex["out_prepare"] = block(full, "PHASE 3", "p03_prepare.json")
    ex["out_features"] = block(full, "PHASE 4", "p04_features.json")
    ex["out_rdd"] = block(clean((LOGS / "pb_rdd2.log").read_text()), "RDD-BASED", "pb_rdd.json")
    ex["out_sql"] = block(clean((LOGS / "pc_sql3.log").read_text()), "DATAFRAME ANALYTICS", "pc_sql.json")

    stream = clean((LOGS / "pe_stream.log").read_text())
    s = [l for l in stream if "STRUCTURED STREAMING" in l or "replaying" in l]
    s = ["=" * 72] + s + ["=" * 72]
    s += ["  " + l[l.index("BATCH"):] for l in stream if "BATCH" in l]
    s += [""] + block(stream, "event-time windows", "pe_streaming.json")
    ex["out_streaming"] = s

    ex["out_classification"] = block(full, "PHASE 5a", "p05_classification.json")

    sweep, label = [], "kmeans k=2"            # the k=2 'start' line fell outside the log
    for l in block(full, "PHASE 5b", "BEST: bisecting"):
        m = re.search(r"\[(\w+) k=(\d)\] start", l)
        if m:
            label = f"{m.group(1)} k={m.group(2)}"
        elif ("silhouette=" in l or "DEGENERATE" in l) and "BEST" not in l:
            sweep.append(f"  {label:<20} {l.strip()}")
    ex["out_clustering"] = (["=" * 72, "PHASE 5b + 6: Clustering (editor behaviour)", "=" * 72,
                             "  editors with >= 5 edits: 108,954"] + sweep + [""] +
                            [l for l in full if "BEST: bisecting" in l])
    ex["out_cluster_profiles"] = block(full, "cluster profiles", "purity of best")
    ex["out_tuning"] = block(clean((LOGS / "p05_tuning.log").read_text()), "PHASE 5c", "p05_tuning.json")
    ex["out_results"] = block(full, "PHASE 6: consolidated", "All phases complete")

    cal = clean((LOGS / "pf_cal_live.log").read_text())
    keep = lambda l: not re.search(r"t=0\.(2[6-9]|3|4[0-6]|5[2-9]|6|7)", l)
    ex["out_calibration"] = [l for l in block(cal, "CALIBRATE", "pf_live_calibrate_live.json") if keep(l)]

    raw = (LOGS / "live_demo_restructure.log").read_text().splitlines()
    raw = [l.replace(str(config.ROOT) + "/", "") for l in raw
           if l.strip() and not any(n in l for n in ("To adjust", "WARN", "Setting default", "[Stage"))]
    head = raw[:raw.index(next(l for l in raw if "MICRO-BATCH 3 " in l)) - 1]
    tail = raw[next(k for k, l in enumerate(raw) if "MICRO-BATCH 72" in l) - 1:]
    ex["out_live_demo"] = head + ["  ..."] + tail

    show = config.ROOT / "reports" / "console" / "dataset_sample.txt"
    if show.exists():
        ex["out_dataset_sample"] = show.read_text().splitlines()
    return ex


def segments(line):
    """Split a line with ANSI codes into (text, colour, bold) pieces."""
    colour, bold, out = FG, False, []
    for part in re.split(r"(\x1b\[[0-9;]*m)", line):
        m = re.fullmatch(r"\x1b\[([0-9;]*)m", part)
        if m:
            code = m.group(1)
            if code in ("0", ""):
                colour, bold = FG, False
            elif code == "1":
                bold = True
            elif code in ANSI:
                colour = ANSI[code]
        elif part:
            out.append((part, colour, bold))
    return out


def render(lines, path, size=17):
    font, font_b = ImageFont.truetype(FONT, size), ImageFont.truetype(FONT_B, size)
    cw = font.getlength("M")
    lh = int(size * 1.35)
    width = int(max(len(re.sub(r"\x1b\[[0-9;]*m", "", l)) for l in lines) * cw) + 48
    img = Image.new("RGB", (max(width, 400), lh * len(lines) + 40), BG)
    d = ImageDraw.Draw(img)
    y = 20
    for line in lines:
        x = 24
        for text, colour, bold in segments(line):
            d.text((x, y), text, font=font_b if bold else font, fill=colour)
            x += cw * len(text)
        y += lh
    img.save(path)


def main():
    TXT.mkdir(parents=True, exist_ok=True)
    try:
        ex = excerpts()
        for name, lines in ex.items():
            (TXT / f"{name}.txt").write_text("\n".join(lines) + "\n")
    except FileNotFoundError:            # logs/ is not committed; fall back to saved excerpts
        ex = {p.stem: p.read_text().splitlines() for p in TXT.glob("out_*.txt")}
    for name, lines in ex.items():
        render(lines, OUT / f"{name}.png")
        print(f"  {name}.png  ({len(lines)} lines)")


if __name__ == "__main__":
    main()
