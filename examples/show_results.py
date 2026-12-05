import argparse
import json
from pathlib import Path
from statistics import mean
from src.utils.config import load_config

RESULTS_DIR = Path(load_config()["results_directory"]) / "runs"


def load_run(run_id):
    result_file = RESULTS_DIR / f"{run_id}.json"
    if not result_file.exists():
        raise FileNotFoundError(f"No saved run found with ID: {run_id}")
    with result_file.open(encoding="utf-8") as file:
        return json.load(file)


def load_runs():
    if not RESULTS_DIR.exists():
        return []
    with_results = []
    for result_file in RESULTS_DIR.glob("*.json"):
        with result_file.open(encoding="utf-8") as file:
            with_results.append(json.load(file))
    return with_results


def compare_runs(ammeter, runs):
    runs = [run for run in runs if run["device"] == ammeter]
    runs.sort(key=lambda run: run["finished_at_utc"])
    if not runs:
        print(f"No saved runs found for {ammeter}.")
        return

    print(f"Ammeter: {ammeter}")
    print(f"{'Run ID':36} {'Finished (UTC)':27} {'Status':10} {'Unit':6} {'Samples':7} {'Mean':12} {'Median':12} {'Std dev':12} {'CV %':9} {'Min':12} {'Max':12}")
    for run in runs:
        statistics = run["statistics"]
        values = [statistics.get(name) for name in ("mean", "median", "standard_deviation", "coefficient_of_variation_percent", "minimum", "maximum")]
        values = [f"{value:.6g}" if value is not None else "N/A" for value in values]
        print(f"{run['run_id']:36} {run['finished_at_utc']:27} {run['status']:10} {run['unit']:6} {run['valid_sample_count']:<7} " + " ".join(f"{value:12}" for value in values))


def summarize_benchmarks(runs):
    groups = {}
    for run in runs:
        accuracy = run.get("accuracy", {})
        if (
            accuracy.get("comparison_method") == "per_sample_mape"
            and accuracy.get("mean_absolute_percentage_error") is not None
        ):
            reference = accuracy["reference_current_a"]
            key = (run["device"], run["unit"], accuracy["synthetic_scale_a_per_unit"])
            groups.setdefault(reference, {}).setdefault(key, []).append(run)

    summaries = {}
    for reference, variants in sorted(groups.items()):
        rows = []
        for (device, unit, scale), device_runs in sorted(variants.items()):
            accuracies = [run["accuracy"] for run in device_runs]
            cvs = [run["statistics"].get("coefficient_of_variation_percent") for run in device_runs]
            cvs = [value for value in cvs if value is not None]
            rows.append({
                "device": device,
                "label": f"{device} ({scale:g} A/{unit})",
                "runs": len(device_runs),
                "current": mean(item["mean_current_a"] for item in accuracies),
                "error": mean(item["mean_absolute_error_a"] for item in accuracies),
                "mape": mean(item["mean_absolute_percentage_error"] for item in accuracies),
                "cv": mean(cvs) if cvs else None,
            })
        summaries[reference] = rows
    return summaries


def compare_accuracy(runs):
    summaries = summarize_benchmarks(runs)
    if not summaries:
        print("No saved simulated benchmark results found.")
        return

    for reference, rows in summaries.items():
        print(f"Simulated reference {reference:g} A")
        print(f"{'Ammeter (synthetic scale)':30} {'Runs':5} {'Simulated mean (A)':18} {'MAE (A)':16} {'MAPE (%)':12} {'CV (%)':10}")
        for row in rows:
            cv_text = f"{row['cv']:.4g}" if row["cv"] is not None else "N/A"
            print(f"{row['label']:30} {row['runs']:<5} {row['current']:<18.6g} {row['error']:<16.6g} {row['mape']:<12.4g} {cv_text}")

        if len({row["device"] for row in rows}) != len(rows):
            print("Ranking omitted because a meter has multiple synthetic scales or units.")
            continue
        if len(rows) > 1:
            print(f"Lowest simulated error: {min(rows, key=lambda row: row['mape'])['device']}")
        consistent = [row for row in rows if row["cv"] is not None]
        if len(consistent) > 1:
            print(f"Most consistent (lowest CV): {min(consistent, key=lambda row: row['cv'])['device']}")


def main():
    parser = argparse.ArgumentParser()
    actions = parser.add_mutually_exclusive_group(required=True)
    actions.add_argument("--list", action="store_true")
    actions.add_argument("--run-id", metavar="ID")
    actions.add_argument("--compare", choices=("greenlee", "entes", "circutor"), metavar="AMMETER")
    actions.add_argument("--accuracy", action="store_true")
    args = parser.parse_args()

    if args.list:
        runs = sorted(load_runs(), key=lambda run: run["finished_at_utc"], reverse=True)
        if not runs:
            print("No saved runs found.")
            return
        for run in runs:
            print(f"{run['run_id']}  {run['device']} ({run['unit']})  {run['status']}  {run['finished_at_utc']}")
        return

    try:
        if args.run_id:
            print(json.dumps(load_run(args.run_id), indent=2))
            return
        if args.compare:
            compare_runs(args.compare, load_runs())
            return
        if args.accuracy:
            compare_accuracy(load_runs())
            return
    except FileNotFoundError as error:
        parser.error(str(error))

if __name__ == "__main__":
    main()
