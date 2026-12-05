import argparse
import math
import sqlite3
import sys
from pathlib import Path

from src.testing.test_framework import AmmeterTestFramework
from src.utils.config import load_config


def main():
    config = load_config()
    settings = config["testing"]
    parser = argparse.ArgumentParser()
    parser.add_argument("--ammeter", choices=("all", "greenlee", "entes", "circutor"), default=settings["ammeter"])
    parser.add_argument("--count", type=int, default=settings["count"])
    parser.add_argument("--duration", type=float, default=settings["duration_seconds"])
    parser.add_argument("--frequency", type=float, default=settings["frequency_hz"])
    parser.add_argument("--simulate-error-every", type=int, default=settings["error_every_n_attempts"])
    args = parser.parse_args()
    if (args.duration is None) != (args.frequency is None):
        parser.error("--duration and --frequency must be used together")
    if args.duration is not None and (
        not math.isfinite(args.duration) or not math.isfinite(args.frequency)
        or args.duration <= 0 or args.frequency <= 0
    ):
        parser.error("--duration and --frequency must be greater than 0")
    if args.simulate_error_every < 0:
        parser.error("--simulate-error-every cannot be negative")

    framework = AmmeterTestFramework(config)
    devices = ("greenlee", "entes", "circutor") if args.ammeter == "all" else (args.ammeter,)
    visualization = config["analysis"]["visualization"]
    save_chart = visualization["enabled"] and "readings" in visualization["plot_types"]
    failed = False
    for device in devices:
        print(f"{device}:")
        result = framework.run_test(
            device, args.count, args.duration, args.frequency, args.simulate_error_every
        )
        failed |= result["status"] == "failed"
        for measurement in result.get("measurements", []):
            print(f"  {measurement}")
        if "attempts_file" in result:
            print(f"  {result['attempt_count']} attempts saved to {result['attempts_file']}")
        print("  statistics:")
        for name, value in result["statistics"].items():
            if value is None:
                value = "N/A"
            elif name == "coefficient_of_variation_percent":
                value = f"{value:.6g}%"
            else:
                value = f"{value} {result['unit']}"
            print(f"    {name}: {value}")
        accuracy = result["accuracy"]
        print(f"  simulated benchmark ({accuracy['reference_current_a']} A reference):")
        print(f"    mean simulated current: {accuracy['mean_current_a']} A")
        print(f"    mean absolute error: {accuracy['mean_absolute_error_a']} A")
        print(f"    mean absolute percentage error: {accuracy['mean_absolute_percentage_error']}%")
        print(f"  status: {result['status']}")
        print(f"  saved: {result['file']}")
        if save_chart and result["valid_sample_count"]:
            output = Path(config["results_directory"]) / "visualizations" / f"run-{result['run_id']}.png"
            try:
                # Import the renderer only for runs that will generate a chart.
                from src.testing.charts import save_readings_chart

                save_readings_chart([result], Path(result["file"]).parent, output)
            except (ImportError, OSError, RuntimeError, ValueError, sqlite3.Error) as error:
                print(f"  Could not save chart: {error}", file=sys.stderr)
            else:
                print(f"  chart: {output}")

    return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
