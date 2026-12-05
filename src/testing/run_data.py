"""Store attempts on disk and analyze readings in bounded batches."""

import json
import math
import sqlite3
from contextlib import closing
from pathlib import Path
from tempfile import TemporaryDirectory

import numpy as np

INLINE_LIMIT = 1024


class RunData:
    def __init__(self, reports_directory):
        self.reports_directory = Path(reports_directory)
        self.attempt_count = 0
        self.valid_count = 0

    def __enter__(self):
        self.reports_directory.mkdir(parents=True, exist_ok=True)
        self.temporary_directory = TemporaryDirectory(dir=self.reports_directory)
        try:
            self.path = Path(self.temporary_directory.name) / "attempts.sqlite3"
            self.connection = sqlite3.connect(self.path)
            self.connection.execute("PRAGMA temp_store = FILE")
            self.connection.execute("""
                CREATE TABLE attempts (
                    id INTEGER PRIMARY KEY,
                    scheduled_offset_seconds REAL,
                    actual_offset_seconds REAL,
                    measurement TEXT NOT NULL,
                    value REAL
                )
            """)
        except BaseException:
            self.__exit__(None, None, None)
            raise
        return self

    def __exit__(self, *_):
        try:
            if hasattr(self, "connection"):
                self.connection.close()
        finally:
            self.temporary_directory.cleanup()

    def append(self, scheduled_offset, actual_offset, measurement, value):
        self.connection.execute(
            "INSERT INTO attempts VALUES (NULL, ?, ?, ?, ?)",
            (scheduled_offset, actual_offset, measurement, value),
        )
        self.attempt_count += 1
        self.valid_count += value is not None

    def analyze(self, reference, scale, metrics):
        count = 0
        mean = squared_deviations = absolute_error = 0.0
        minimum, maximum = math.inf, -math.inf
        cursor = self.connection.execute("SELECT value FROM attempts WHERE value IS NOT NULL")
        while rows := cursor.fetchmany(8192):
            values = np.asarray(rows, dtype=np.float64).ravel()
            batch_mean = float(values.mean())
            total = count + len(values)
            delta = batch_mean - mean
            # Combine the two groups' sums of squared deviations around their means.
            squared_deviations += (
                float(np.square(values - batch_mean).sum()) + delta**2 * count * len(values) / total
            )
            mean += delta * len(values) / total
            count = total
            minimum = min(minimum, float(values.min()))
            maximum = max(maximum, float(values.max()))
            absolute_error += float(np.abs(values * scale - reference).sum())

        median = None
        if count and "median" in metrics:
            middle = self.connection.execute("""
                SELECT value FROM attempts WHERE value IS NOT NULL
                ORDER BY value LIMIT ? OFFSET ?
            """, (2 - count % 2, (count - 1) // 2))
            median = sum(value for (value,) in middle) / (2 - count % 2)
        deviation = math.sqrt(squared_deviations / (count - 1)) if count > 1 else None
        statistics = {
            "mean": mean if count else None,
            "median": median,
            "standard_deviation": deviation,
            "minimum": minimum if count else None,
            "maximum": maximum if count else None,
        }
        statistics = {name: statistics[name] for name in metrics}
        statistics["coefficient_of_variation_percent"] = (
            deviation / abs(mean) * 100 if deviation is not None and mean else None
        )
        mean_current = mean * scale if count else None
        mae = absolute_error / count if count else None
        return statistics, {
            "benchmark_type": "simulated",
            "comparison_method": "per_sample_mape",
            "reference_current_a": reference,
            "synthetic_scale_a_per_unit": scale,
            "mean_current_a": mean_current,
            "mean_error_a": mean_current - reference if count else None,
            "mean_absolute_error_a": mae,
            "mean_absolute_percentage_error": mae / reference * 100 if count else None,
        }

    def save(self, result):
        report = self.reports_directory / f"{result['run_id']}.json"
        temporary_report = self.path.with_name("report.json")
        archive = None
        if self.attempt_count <= INLINE_LIMIT:
            attempts = list(read_attempts(self.connection))
            result["attempts"] = attempts
            result["measurements"] = [attempt["measurement"] for attempt in attempts]
        else:
            archive = report.with_suffix(".sqlite3")
            result["attempts_file"] = archive.name

        with temporary_report.open("w", encoding="utf-8") as file:
            json.dump(result, file, indent=2, allow_nan=False)
        if archive:
            self.connection.commit()
            self.connection.close()
            self.path.replace(archive)
        try:
            temporary_report.replace(report)
        except BaseException:
            if archive:
                archive.unlink()
            raise
        return report


def read_attempts(connection):
    cursor = connection.execute("""
        SELECT scheduled_offset_seconds, actual_offset_seconds, measurement
        FROM attempts ORDER BY id
    """)
    return (
        {
            "scheduled_offset_seconds": scheduled,
            "actual_offset_seconds": actual,
            "measurement": measurement,
        }
        for scheduled, actual, measurement in cursor
    )


def iter_attempts(report, directory):
    if "attempts_file" in report:
        path = Path(directory) / f"{report['run_id']}.sqlite3"
        with closing(sqlite3.connect(path.resolve().as_uri() + "?mode=ro", uri=True)) as connection:
            yield from read_attempts(connection)
    elif "attempts" in report:
        yield from report["attempts"]
    else:
        for measurement in report.get("measurements", []):
            yield {"measurement": measurement}
