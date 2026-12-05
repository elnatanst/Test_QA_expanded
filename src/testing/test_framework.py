import json
import math
from datetime import datetime, timezone
from pathlib import Path
from statistics import mean, median, stdev
from time import monotonic, sleep
from uuid import uuid4

from Ammeters.client import parse_measurement, request_current_from_ammeter
from src.utils.config import load_config
from src.utils.logger import TestLogger


class AmmeterTestFramework:
    def __init__(self, config=None):
        self.config = config or load_config()

    @staticmethod
    def _run_sampling(count, duration, frequency, start, take_measurement, measurements):
        missed_schedule_count = 0
        if duration is None:
            configuration = {"count": count}
            for _ in range(count):
                take_measurement(None)
        else:
            configuration = {"duration_seconds": duration, "frequency_hz": frequency}
            expected_samples = duration * frequency
            if not math.isfinite(expected_samples):
                raise ValueError("duration multiplied by frequency is too large")
            sample_count = math.ceil(expected_samples)
            sample_number = 0
            while sample_number < sample_count:
                scheduled_offset = sample_number / frequency
                wait = start + scheduled_offset - monotonic()
                if wait > 0:
                    sleep(wait)
                now_offset = monotonic() - start
                if now_offset >= duration:
                    missed_schedule_count += sample_count - sample_number
                    break
                take_measurement(scheduled_offset)
                sample_number += 1
                next_sample = math.ceil((monotonic() - start) * frequency)
                skipped = max(0, min(next_sample - sample_number, sample_count - sample_number))
                missed_schedule_count += skipped
                sample_number += skipped
        return configuration, missed_schedule_count

    @staticmethod
    def _measurement_values(measurements, unit):
        values = []
        for measurement in measurements:
            value = parse_measurement(measurement, unit)
            if value is not None:
                values.append(value)
        return values

    @staticmethod
    def _statistics(values):
        return {
            "mean": mean(values) if values else None,
            "median": median(values) if values else None,
            "standard_deviation": stdev(values) if len(values) > 1 else None,
            "minimum": min(values) if values else None,
            "maximum": max(values) if values else None,
            "coefficient_of_variation_percent": (
                stdev(values) / abs(mean(values)) * 100
                if len(values) > 1 and mean(values) != 0
                else None
            ),
        }

    @staticmethod
    def _accuracy(values, reference_current, scale):
        calibrated_values = [value * scale for value in values]
        mean_current_a = mean(calibrated_values) if calibrated_values else None
        mean_error_a = mean_current_a - reference_current if mean_current_a is not None else None
        # Calculate error per sample so opposite errors cannot cancel each other out.
        mean_absolute_error_a = (
            mean(abs(value - reference_current) for value in calibrated_values)
            if calibrated_values else None
        )
        mean_absolute_percentage_error = (
            mean(abs(value - reference_current) / reference_current * 100
                 for value in calibrated_values)
            if calibrated_values else None
        )
        return {
            "benchmark_type": "simulated",
            "comparison_method": "per_sample_mape",
            "reference_current_a": reference_current,
            "synthetic_scale_a_per_unit": scale,
            "mean_current_a": mean_current_a,
            "mean_error_a": mean_error_a,
            "mean_absolute_error_a": mean_absolute_error_a,
            "mean_absolute_percentage_error": mean_absolute_percentage_error,
        }

    @staticmethod
    def _save_report(result, results_directory):
        result_file = Path(results_directory) / "runs" / f"{result['run_id']}.json"
        result_file.parent.mkdir(parents=True, exist_ok=True)
        temporary_file = result_file.with_suffix(".tmp")
        with temporary_file.open("w", encoding="utf-8") as file:
            json.dump(result, file, indent=2, allow_nan=False)
        temporary_file.replace(result_file)
        return result_file

    def run_test(
        self,
        ammeter_type: str,
        count: int | None = 1,
        duration: float | None = None,
        frequency: float | None = None,
        error_every_n_attempts: int | None = None,
    ) -> dict:
        if (duration is None) != (frequency is None):
            raise ValueError("duration and frequency must be used together")
        if duration is not None and (
            not math.isfinite(duration) or not math.isfinite(frequency)
            or duration <= 0 or frequency <= 0
        ):
            raise ValueError("duration and frequency must be greater than 0")
        if count is None or count < 1:
            count = 1
        if ammeter_type not in self.config["ammeters"]:
            raise ValueError("Unknown ammeter: " + ammeter_type)
        if error_every_n_attempts is None:
            error_every_n_attempts = self.config["testing"].get("error_every_n_attempts", 0)
        if not isinstance(error_every_n_attempts, int) or error_every_n_attempts < 0:
            raise ValueError("error_every_n_attempts must be a non-negative integer")

        device = self.config["ammeters"][ammeter_type]
        port = device["port"]
        command = device["command"].encode("utf-8")
        unit = device["unit"]
        host = self.config["host"]
        client_timeout = self.config["client_timeout_seconds"]
        benchmark = self.config["accuracy_benchmark"]
        reference_current = benchmark["reference_current_a"]
        scale = benchmark["synthetic_scale_a_per_unit"][ammeter_type]
        if (
            not math.isfinite(reference_current) or not math.isfinite(scale)
            or reference_current <= 0 or scale <= 0
        ):
            raise ValueError("benchmark reference and scales must be greater than 0")
        run_id = str(uuid4())
        results_directory = self.config["results_directory"]
        logger = TestLogger(run_id, results_directory)
        try:
            started_at = datetime.now(timezone.utc).isoformat()
            start = monotonic()
            measurements = []
            attempts = []
            logger.info(
                f"Starting {ammeter_type} test with count={count}, "
                f"duration={duration}, frequency={frequency}"
            )

            def take_measurement(scheduled_offset):
                actual_offset = monotonic() - start
                attempt_number = len(measurements) + 1
                if error_every_n_attempts and attempt_number % error_every_n_attempts == 0:
                    measurement = "ERROR: Simulated measurement failure"
                else:
                    try:
                        timeout = client_timeout
                        if duration is not None:
                            timeout = min(timeout, duration - (monotonic() - start))
                        if timeout <= 0:
                            raise TimeoutError("Sampling duration elapsed")
                        measurement = request_current_from_ammeter(port, command, host, timeout)
                    except (OSError, UnicodeError) as error:
                        measurement = f"ERROR: {error}"
                if not measurement.startswith("ERROR:") and parse_measurement(measurement, unit) is None:
                    measurement = f"ERROR: Invalid measurement: {measurement}"
                measurements.append(measurement)
                attempts.append({
                    "scheduled_offset_seconds": scheduled_offset,
                    "actual_offset_seconds": actual_offset,
                    "measurement": measurement,
                })
                log = logger.error if measurement.startswith("ERROR:") else logger.info
                log(
                    f"Attempt {attempt_number}: scheduled={scheduled_offset}, "
                    f"actual={actual_offset:.6f}, result={measurement}"
                )

            configuration, missed_schedule_count = self._run_sampling(
                count, duration, frequency, start, take_measurement, measurements
            )

            configuration.update({
                "host": host,
                "port": port,
                "command": command.decode("utf-8"),
                "client_timeout_seconds": client_timeout,
                "results_directory": results_directory,
                "measurement": device["measurement"],
            })

            values = self._measurement_values(measurements, unit)
            statistics = self._statistics(values)
            accuracy = self._accuracy(values, reference_current, scale)

            finished_at = datetime.now(timezone.utc).isoformat()
            if not values:
                status = "failed"
            elif len(values) == len(measurements) and missed_schedule_count == 0:
                status = "success"
            else:
                status = "partial"
            result = {
                "run_id": run_id,
                "device": ammeter_type,
                "unit": unit,
                "status": status,
                "started_at_utc": started_at,
                "finished_at_utc": finished_at,
                "configuration": configuration,
                "attempt_count": len(measurements),
                "valid_sample_count": len(values),
                "missed_schedule_count": missed_schedule_count,
                "attempts": attempts,
                "measurements": measurements,
                "statistics": statistics,
                "accuracy": accuracy,
            }
            result["configuration"]["error_every_n_attempts"] = error_every_n_attempts
            result["configuration"]["reference_current_a"] = reference_current
            result["configuration"]["synthetic_scale_a_per_unit"] = scale

            result_file = self._save_report(result, results_directory)
            logger.info(
                f"Finished with status={status}, attempts={len(measurements)}, "
                f"valid_samples={len(values)}, missed_slots={missed_schedule_count}"
            )

            result["file"] = str(result_file)
            return result
        finally:
            logger.close()
