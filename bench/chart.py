"""Draws bench/results/throughput.svg from bench/results/summary.csv."""
import csv
from pathlib import Path

RESULTS = Path(__file__).with_name("results")
LIBRARIES = ["bloodsplit", "fast-text-splitter", "langchain", "chonkie", "semantic-text-splitter"]
LABELS = {"langchain": "LangChain", "chonkie": "chonkie *", "semantic-text-splitter": "semantic-text-splitter *"}
CORPORA = {"english": "English prose", "markdown": "Markdown", "code": "Source code", "persian": "Persian"}

WIDTH, LEFT, RIGHT, ROW, BAR = 720, 190, 70, 22, 14

STYLE = """
 text { font: 13px system-ui, -apple-system, 'Segoe UI', sans-serif; fill: #52514e }
 .title { font-size: 15px; font-weight: 600; fill: #0b0b0b }
 .group { font-weight: 600; fill: #0b0b0b }
 .surface { fill: #fcfcfb }
 .ours { fill: #b3121b }
 .other { fill: #b5aaaa }
 .spread { stroke: #0b0b0b; stroke-width: 1.5 }
 @media (prefers-color-scheme: dark) {
  text { fill: #c3c2b7 }
  .title, .group { fill: #ffffff }
  .surface { fill: #1a1a19 }
  .ours { fill: #ff4a53 }
  .other { fill: #6e6263 }
  .spread { stroke: #ffffff }
 }
"""


def main():
    with open(RESULTS / "summary.csv", newline="") as file:
        rows = {(r["corpus"], r["library"]): r for r in csv.DictReader(file) if r["metric"] == "throughput"}
    top = max(float(r["q3"]) for r in rows.values())
    scale = (WIDTH - LEFT - RIGHT) / top
    out, y = [], 56
    for corpus, title in CORPORA.items():
        out.append(f'<text class="group" x="12" y="{y}">{title}</text>')
        y += 8
        for library in LIBRARIES:
            row = rows[corpus, library]
            median, q1, q3 = (float(row[k]) for k in ("median", "q1", "q3"))
            end, middle = LEFT + median * scale, y + BAR / 2
            kind = "ours" if library == "bloodsplit" else "other"
            out.append(f'<text x="{LEFT - 8}" y="{y + 11}" text-anchor="end">{LABELS.get(library, library)}</text>')
            # Square at the baseline, rounded at the data end.
            out.append(f'<path class="{kind}" d="M{LEFT} {y}H{end - 3:.1f}q3 0 3 3v{BAR - 6}q0 3 -3 3H{LEFT}z"/>')
            out.append(f'<line class="spread" x1="{LEFT + q1 * scale:.1f}" x2="{LEFT + q3 * scale:.1f}" '
                       f'y1="{middle}" y2="{middle}"/>')
            out.append(f'<text x="{max(end, LEFT + q3 * scale) + 6:.1f}" y="{y + 11}">{median:,.0f}</text>')
            y += ROW
        y += 24
    out.append(f'<text x="12" y="{y}">* produces different chunks, so not like for like. The black line spans the middle half of the runs.</text>')
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {WIDTH} {y + 14}" width="{WIDTH}" role="img" '
           f'aria-label="Splitting throughput in MB/s for four libraries on four texts">\n<style>{STYLE}</style>\n'
           f'<rect class="surface" width="100%" height="100%" rx="8"/>\n'
           f'<text class="title" x="12" y="28">Throughput in MB/s (higher is better, median of 15 runs)</text>\n'
           + "\n".join(out) + "\n</svg>\n")
    (RESULTS / "throughput.svg").write_text(svg)


if __name__ == "__main__":
    main()
