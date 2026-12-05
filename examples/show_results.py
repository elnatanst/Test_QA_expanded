import argparse
import json
from pathlib import Path

import pandas as pd

from src.testing.run_data import iter_attempts
from src.utils.config import load_config

RESULTS_DIR = Path(load_config()["results_directory"]) / "runs"


def load_run(run_id):
    result_file = RESULTS_DIR / f"{run_id}.json"
    if not result_file.exists():
        raise FileNotFoundError(f"No saved run found with ID: {run_id}")
    with result_file.open(encoding="utf-8") as file:
        return json.load(file)


def load_runs():
    for result_file in RESULTS_DIR.glob("*.json"):
        with result_file.open(encoding="utf-8") as file:
            report = json.load(file)
        # Legacy reports embed samples. Release them before reading the next file.
        report.pop("attempts", None)
        report.pop("measurements", None)
        yield report


def compare_runs(ammeter, runs, csv_path=None):
    runs = [run for run in runs if run["device"] == ammeter]
    runs.sort(key=lambda run: run["finished_at_utc"])
    if not runs:
        print(f"No saved runs found for {ammeter}.")
        return

    if csv_path:
        table = pd.DataFrame.from_records(
            [
                {
                    "run_id": run["run_id"], "finished_at_utc": run["finished_at_utc"],
                    "status": run["status"], "unit": run["unit"],
                    "valid_sample_count": run["valid_sample_count"],
                    "attempt_count": run["attempt_count"],
                    "missed_schedule_count": run["missed_schedule_count"],
                    **run["statistics"],
                }
                for run in runs
            ]
        )
        table.to_csv(csv_path, index=False)
        print(f"Saved: {csv_path}")
        return

    print(f"Ammeter: {ammeter}")
    print(f"{'Run ID':36} {'Finished (UTC)':27} {'Status':10} {'Unit':6} {'Samples':7} {'Mean':12} {'Median':12} {'Std dev':12} {'CV %':9} {'Min':12} {'Max':12}")
    for run in runs:
        statistics = run["statistics"]
        values = [statistics.get(name) for name in ("mean", "median", "standard_deviation", "coefficient_of_variation_percent", "minimum", "maximum")]
        values = [f"{value:.6g}" if value is not None else "N/A" for value in values]
        print(f"{run['run_id']:36} {run['finished_at_utc']:27} {run['status']:10} {run['unit']:6} {run['valid_sample_count']:<7} " + " ".join(f"{value:12}" for value in values))


def summarize_benchmarks(runs):
    records = []
    for run in runs:
        accuracy = run.get("accuracy", {})
        if (
            accuracy.get("comparison_method") == "per_sample_mape"
            and accuracy.get("mean_absolute_percentage_error") is not None
        ):
            records.append({
                "reference": accuracy["reference_current_a"],
                "device": run["device"],
                "unit": run["unit"],
                "scale": accuracy["synthetic_scale_a_per_unit"],
                "current": accuracy["mean_current_a"],
                "error": accuracy["mean_absolute_error_a"],
                "mape": accuracy["mean_absolute_percentage_error"],
                "cv": run["statistics"].get("coefficient_of_variation_percent"),
            })
    if not records:
        return {}
    summary = pd.DataFrame.from_records(records).groupby(
        ["reference", "device", "unit", "scale"], as_index=False
    ).agg(
        runs=("mape", "size"), current=("current", "mean"), error=("error", "mean"),
        mape=("mape", "mean"), cv=("cv", "mean"),
    )
    summaries = {}
    for row in summary.itertuples(index=False):
        summaries.setdefault(row.reference, []).append({
            "device": row.device,
            "label": f"{row.device} ({row.scale:g} A/{row.unit})",
            "runs": row.runs,
            "current": row.current,
            "error": row.error,
            "mape": row.mape,
            "cv": None if pd.isna(row.cv) else row.cv,
        })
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
    parser.add_argument("--attempts", action="store_true", help="Stream attempts as JSON lines (requires --run-id)")
    parser.add_argument("--csv", type=Path, help="Save a comparison table (requires --compare)")
    args = parser.parse_args()
    if args.attempts and not args.run_id:
        parser.error("--attempts requires --run-id")
    if args.csv and not args.compare:
        parser.error("--csv requires --compare")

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
            report = load_run(args.run_id)
            if args.attempts:
                for attempt in iter_attempts(report, RESULTS_DIR):
                    print(json.dumps(attempt, ensure_ascii=False))
            else:
                print(json.dumps(report, indent=2))
            return
        if args.compare:
            compare_runs(args.compare, load_runs(), args.csv)
            return
        if args.accuracy:
            compare_accuracy(load_runs())
            return
    except FileNotFoundError as error:
        parser.error(str(error))

if __name__ == "__main__":
    main()
