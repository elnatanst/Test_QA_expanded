import argparse
import heapq
from pathlib import Path

from matplotlib.figure import Figure

from examples.show_results import RESULTS_DIR, load_run, load_runs, summarize_benchmarks
from src.testing.charts import save_png, save_readings_chart
from src.utils.config import load_config

MAX_HISTORY_RUNS = 20


def plot_accuracy(figure, summaries):
    if not summaries:
        raise ValueError("No saved simulated benchmark results found")
    figure.set_size_inches(9, 3.8 * len(summaries))
    for axes, (reference, rows) in zip(figure.subplots(len(summaries), squeeze=False).flat, summaries.items()):
        positions = range(len(rows))
        axes.barh([index + 0.18 for index in positions], [row["mape"] for row in rows], 0.34, label="MAPE")
        cv = [(index - 0.18, row["cv"]) for index, row in enumerate(rows) if row["cv"] is not None]
        if cv:
            indices, values = zip(*cv)
            axes.barh(indices, values, 0.34, label="Coefficient of variation")
        axes.set_yticks(list(positions), [row["label"] for row in rows])
        axes.set(title=f"Simulated reference {reference:g} A", xlabel="Percent")
        axes.legend()


def main():
    parser = argparse.ArgumentParser()
    view = parser.add_mutually_exclusive_group(required=True)
    view.add_argument("--ammeter", choices=("greenlee", "entes", "circutor"))
    view.add_argument("--run-id")
    view.add_argument("--accuracy", action="store_true")
    args = parser.parse_args()

    config = load_config()
    visualization = config["analysis"]["visualization"]
    kind = "accuracy" if args.accuracy else "history" if args.ammeter else "readings"
    if not visualization["enabled"] or kind not in visualization["plot_types"]:
        parser.error(f"The {kind} chart is disabled in configuration")

    directory = Path(config["results_directory"]) / "visualizations"
    try:
        if args.accuracy:
            figure = Figure(figsize=(9, 5), layout="constrained")
            plot_accuracy(figure, summarize_benchmarks(load_runs()))
            output = directory / "accuracy.png"
            save_png(figure, output)
        elif args.run_id:
            report = load_run(args.run_id)
            output = directory / f"run-{report['run_id']}.png"
            save_readings_chart([report], RESULTS_DIR, output)
        else:
            matching = (
                run for run in load_runs()
                if run["device"] == args.ammeter and run["valid_sample_count"]
            )
            recent = heapq.nlargest(MAX_HISTORY_RUNS, matching, key=lambda run: run["finished_at_utc"])
            reports = [load_run(run["run_id"]) for run in reversed(recent)]
            output = directory / f"{args.ammeter}.png"
            save_readings_chart(reports, RESULTS_DIR, output)
    except (OSError, ValueError) as error:
        parser.error(str(error))

    print(f"Saved: {output}")


if __name__ == "__main__":
    main()
