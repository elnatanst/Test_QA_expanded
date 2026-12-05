import argparse
import html
import json
from pathlib import Path
from Ammeters.client import parse_measurement
from examples.show_results import summarize_benchmarks
from src.utils.config import load_config

RESULTS_DIRECTORY = Path(load_config()["results_directory"])
RESULTS = RESULTS_DIRECTORY / "runs"
COLORS = ("#2563eb", "#dc2626", "#16a34a", "#9333ea", "#ea580c")


def accuracy_chart_for_reference(rows):
    groups = {row["label"]: (row["mape"], row["cv"]) for row in rows}
    width, height, pad = 800, 400, 55
    maximum = max(value for values in groups.values() for value in values if value is not None) or 1
    chart_height = height - 2 * pad
    bars = []
    labels = []
    names = sorted(groups)
    group_width = (width - 2 * pad) / len(names)
    for index, name in enumerate(names):
        x = pad + index * group_width + group_width / 2
        for offset, value, color in ((-14, groups[name][0], COLORS[0]), (14, groups[name][1], COLORS[1])):
            if value is None:
                continue
            bar_height = value * chart_height / maximum
            bars.append(f'<rect x="{x+offset-9:.1f}" y="{height-pad-bar_height:.1f}" width="18" height="{bar_height:.1f}" fill="{color}"/>')
            bars.append(f'<text x="{x+offset:.1f}" y="{height-pad-bar_height-5:.1f}" text-anchor="middle">{value:.3g}</text>')
        labels.append(f'<text x="{x:.1f}" y="{height-20}" text-anchor="middle">{html.escape(name)}</text>')
    svg = f'<svg viewBox="0 0 {width} {height}"><line x1="{pad}" y1="{height-pad}" x2="{width-pad}" y2="{height-pad}" stroke="#555"/>{"".join(bars + labels)}</svg>'
    legend = '<p><span style="color:#2563eb">■</span> Mean absolute percentage error (%) &nbsp; <span style="color:#dc2626">■</span> Coefficient of variation (%)</p>'
    return svg + legend


def make_accuracy_chart(reports):
    summaries = summarize_benchmarks(reports)
    if not summaries:
        return None
    sections = "".join(
        f"<h2>Simulated reference {reference:g} A</h2>{accuracy_chart_for_reference(rows)}"
        for reference, rows in summaries.items()
    )
    return (
        '<meta charset="utf-8"><title>Simulated accuracy and consistency</title>'
        '<style>body{font:16px sans-serif;max-width:900px;margin:2rem auto}svg{width:100%}</style>'
        '<h1>Simulated accuracy and consistency</h1>'
        '<p>Each group uses its saved reference and synthetic scale. Lower values indicate less error or variation.</p>'
        + sections
    )


def main():
    parser = argparse.ArgumentParser()
    view = parser.add_mutually_exclusive_group(required=True)
    view.add_argument("--ammeter", choices=("greenlee", "entes", "circutor"))
    view.add_argument("--run-id")
    view.add_argument("--accuracy", action="store_true")
    args = parser.parse_args()
    runs = []
    reports = []
    for path in RESULTS.glob("*.json"):
        run = json.loads(path.read_text(encoding="utf-8"))
        if args.run_id and run.get("run_id") != args.run_id:
            continue
        if args.ammeter and run.get("device") != args.ammeter:
            continue
        reports.append(run)
        values = []
        for measurement in run.get("measurements", []):
            value = parse_measurement(measurement, run["unit"])
            if value is not None:
                values.append(value)
        if values:
            runs.append((run["run_id"], values, run["unit"], run["device"], path.stem, run.get("finished_at_utc", "")))

    if args.accuracy:
        page = make_accuracy_chart(reports)
        if page is None:
            parser.error("No saved simulated benchmark results found")
        output = RESULTS_DIRECTORY / "visualizations/accuracy.html"
        output.parent.mkdir(parents=True, exist_ok=True)
        output.write_text(page, encoding="utf-8")
        print(f"Saved: {output}")
        return

    if not runs:
        selection = f"run {args.run_id}" if args.run_id else args.ammeter
        parser.error(f"No saved measurements found for {selection}")
    runs.sort(key=lambda run: run[5])

    if len({run[2] for run in runs}) > 1:
        parser.error("Saved runs use different units. Use --run-id to chart one run.")
    ammeter = args.ammeter or runs[0][3]

    width, height, pad = 800, 400, 40
    all_values = [value for _, values, _, _, _, _ in runs for value in values]
    low, high = min(all_values), max(all_values)
    if low == high:
        low, high = low - 1, high + 1
    count = max(len(values) for _, values, _, _, _, _ in runs)
    points = []
    legend = []
    for index, (run_id, values, _, _, _, _) in enumerate(runs):
        color = COLORS[index % len(COLORS)]
        coordinates = []
        for sample, value in enumerate(values):
            x = pad + sample * (width - 2 * pad) / max(count - 1, 1)
            y = height - pad - (value - low) * (height - 2 * pad) / (high - low)
            coordinates.append(f"{x:.1f},{y:.1f}")
        points.append(f'<polyline points="{" ".join(coordinates)}" stroke="{color}"/>')
        for coordinate in coordinates:
            x, y = coordinate.split(",")
            points.append(f'<circle cx="{x}" cy="{y}" r="3" fill="{color}"/>')
        legend.append(f'<li style="color:{color}">{html.escape(run_id)}</li>')

    chart = f'<svg viewBox="0 0 {width} {height}"><polyline points="{pad},{pad} {pad},{height-pad} {width-pad},{height-pad}" stroke="#555"/>{"".join(points)}<text x="4" y="{pad}">{high:.5g}</text><text x="4" y="{height-pad}">{low:.5g}</text></svg>'
    page = f'<meta charset="utf-8"><title>{html.escape(ammeter)} readings</title><style>body{{font:16px sans-serif;max-width:900px;margin:2rem auto}}svg{{width:100%}}polyline{{fill:none;stroke-width:2}}li{{overflow-wrap:anywhere}}</style><h1>{html.escape(ammeter.title())} readings ({html.escape(runs[0][2])})</h1>{chart}<p>Readings by sample number; each color is one run.</p><ul>{"".join(legend)}</ul>'
    name = f"{ammeter}.html" if args.ammeter else f"run-{runs[0][4]}.html"
    output = RESULTS_DIRECTORY / "visualizations" / name
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(page, encoding="utf-8")
    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
