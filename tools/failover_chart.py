"""Turn a failover_probe.py CSV into an SVG timeline: one lane per backend, failures in red.

    python tools/failover_chart.py evidence/aws-failover.csv evidence/aws-failover.svg \
        --title "AWS: terminate one app instance" --event "04:51:10=instance terminated"

Standard library only.
"""

import argparse
import csv
from datetime import datetime
from html import escape

W, LEFT, RIGHT, TOP, LANE = 1200, 300, 30, 70, 34
COLORS = ["#2f8f5b", "#3d6fb6", "#b5762a", "#7a5ccf", "#1f9aa5", "#8a8f2a"]


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("csv")
    ap.add_argument("svg")
    ap.add_argument("--title", default="Failover drill")
    ap.add_argument("--event", action="append", default=[], help="HH:MM:SS=label (local time)")
    args = ap.parse_args()

    rows = []
    with open(args.csv) as f:
        for r in csv.DictReader(f):
            rows.append((float(r["epoch"]), int(r["status"]), r["served_by"], int(r["latency_ms"])))
    t0, t1 = rows[0][0], rows[-1][0]
    day = datetime.fromtimestamp(t0).date()

    backends = []
    for _, status, who, _ in rows:
        if status == 200 and who not in backends:
            backends.append(who)
    lanes = backends + ["failed request"]
    plot_h = LANE * len(lanes)
    lat_top = TOP + plot_h + 40
    lat_h = 110
    H = lat_top + lat_h + 60

    def x(t: float) -> float:
        return LEFT + (t - t0) / max(1e-9, t1 - t0) * (W - LEFT - RIGHT)

    ok = [r for r in rows if r[1] == 200]
    gap, gap_a, gap_b = 0.0, None, None
    for a, b in zip(ok, ok[1:], strict=False):
        if b[0] - a[0] > gap:
            gap, gap_a, gap_b = b[0] - a[0], a[0], b[0]
    failed = len(rows) - len(ok)

    out = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 {W} {H}" width="{W}" height="{H}" '
        'font-family="Segoe UI, Arial, sans-serif" font-size="13">',
        f'<rect width="{W}" height="{H}" fill="#fff"/>',
        f'<text x="{LEFT}" y="30" font-size="18" font-weight="600">{escape(args.title)}</text>',
        f'<text x="{LEFT}" y="52" fill="#555">{len(rows)} requests, {failed} failed '
        f"({100 * failed / len(rows):.1f}%) · longest gap between successful answers: "
        f'<tspan font-weight="600" fill="#b22">{gap:.2f} s</tspan></text>',
    ]
    for i, name in enumerate(lanes):
        y = TOP + i * LANE + LANE / 2
        out.append(f'<line x1="{LEFT}" x2="{W - RIGHT}" y1="{y}" y2="{y}" stroke="#eee"/>')
        out.append(f'<text x="{LEFT - 10}" y="{y + 4}" text-anchor="end">{escape(name)}</text>')
    if gap_a:
        out.append(
            f'<rect x="{x(gap_a)}" y="{TOP}" width="{max(2, x(gap_b) - x(gap_a))}" height="{plot_h}" '
            'fill="#b22" opacity="0.12"/>'
        )
    for t, status, who, _ in rows:
        if status == 200:
            i = backends.index(who)
            y = TOP + i * LANE + LANE / 2
            out.append(f'<circle cx="{x(t):.1f}" cy="{y}" r="3" fill="{COLORS[i % len(COLORS)]}"/>')
        else:
            y = TOP + len(backends) * LANE + LANE / 2
            out.append(f'<text x="{x(t):.1f}" y="{y + 4}" text-anchor="middle" fill="#b22" font-weight="700">×</text>')

    # latency sparkline
    max_lat = max(r[3] for r in rows) or 1
    pts = " ".join(f"{x(t):.1f},{lat_top + lat_h - lat / max_lat * lat_h:.1f}" for t, _, _, lat in rows)
    out.append(f'<text x="{LEFT - 10}" y="{lat_top + 12}" text-anchor="end">latency (max {max_lat} ms)</text>')
    box = f'x="{LEFT}" y="{lat_top}" width="{W - LEFT - RIGHT}" height="{lat_h}"'
    out.append(f'<rect {box} fill="#fafafa" stroke="#ddd"/>')
    out.append(f'<polyline points="{pts}" fill="none" stroke="#555" stroke-width="1"/>')

    # time axis every 10 s
    axis_y = lat_top + lat_h + 20
    start = int(t0) - int(t0) % 10 + 10
    for t in range(start, int(t1) + 1, 10):
        out.append(f'<line x1="{x(t)}" x2="{x(t)}" y1="{TOP}" y2="{lat_top + lat_h}" stroke="#f0f0f0"/>')
        out.append(
            f'<text x="{x(t)}" y="{axis_y}" text-anchor="middle" fill="#777">'
            f"{datetime.fromtimestamp(t):%H:%M:%S}</text>"
        )

    for ev in args.event:
        hhmmss, label = ev.split("=", 1)
        t = datetime.combine(day, datetime.strptime(hhmmss, "%H:%M:%S").time()).timestamp()
        if t0 <= t <= t1:
            out.append(
                f'<line x1="{x(t)}" x2="{x(t)}" y1="{TOP - 8}" y2="{lat_top + lat_h}" '
                'stroke="#b22" stroke-dasharray="4 3"/>'
            )
            out.append(f'<text x="{x(t) + 4}" y="{TOP - 10}" fill="#b22" font-weight="600">{escape(label)}</text>')
    out.append("</svg>")
    with open(args.svg, "w", encoding="utf-8") as f:
        f.write("\n".join(out))
    print(f"wrote {args.svg}: gap {gap:.2f}s, {failed} failed of {len(rows)}")


if __name__ == "__main__":
    main()
