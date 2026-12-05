import copy
import json
import tempfile
import sys
from contextlib import redirect_stderr, redirect_stdout
from io import StringIO
from itertools import count
import unittest
from pathlib import Path
from unittest.mock import patch

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
from examples.run_tests import main as run_tests
from src.testing.run_data import iter_attempts
from src.testing.test_framework import AmmeterTestFramework
from src.utils.config import load_config


class AmmeterModelTests(unittest.TestCase):
    def test_greenlee_uses_configured_voltage_and_resistance(self):
        meter = GreenleeAmmeter(
            5000,
            measurement={"voltage_v": [2, 2], "resistance_ohm": [4, 4]},
        )
        self.assertEqual(meter.measure_current(), 0.5)

    def test_entes_uses_configured_field_and_calibration(self):
        meter = EntesAmmeter(
            5001,
            measurement={
                "magnetic_field_t": [0.02, 0.02],
                "calibration_a_per_t": [500, 500],
            },
        )
        self.assertEqual(meter.measure_current(), 10)

    def test_circutor_uses_configured_sample_count_and_ranges(self):
        meter = CircutorAmmeter(
            5002,
            measurement={
                "sample_count": 2,
                "voltage_v": [1, 1],
                "time_step_seconds": [0.5, 0.5],
            },
        )
        self.assertEqual(meter.measure_current(), 1)


class AmmeterFrameworkTests(unittest.TestCase):
    def setUp(self):
        self.temp_dir = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp_dir.cleanup)
        self.config = copy.deepcopy(load_config())
        self.config["results_directory"] = self.temp_dir.name
        self.framework = AmmeterTestFramework(self.config)

    def test_fixed_count_saves_report_and_log(self):
        with patch(
            "src.testing.test_framework.request_current_from_ammeter",
            side_effect=("1 A", "3 A"),
        ):
            result = self.framework.run_test("greenlee", count=2)

        self.assertEqual(result["status"], "success")
        self.assertEqual(result["attempt_count"], 2)
        self.assertEqual(result["statistics"]["mean"], 2)
        run_file = Path(self.temp_dir.name, "runs", f"{result['run_id']}.json")
        log_file = Path(self.temp_dir.name, "logs", f"{result['run_id']}.log")
        self.assertTrue(run_file.exists())
        self.assertTrue(log_file.exists())
        self.assertEqual(json.loads(run_file.read_text())["run_id"], result["run_id"])
        self.assertIn("Attempt 2", log_file.read_text())

    def test_timed_sampling_records_scheduled_offsets(self):
        with (
            patch("src.testing.test_framework.request_current_from_ammeter", return_value="2 A"),
            patch("src.testing.test_framework.monotonic", return_value=0),
            patch("src.testing.test_framework.sleep"),
        ):
            result = self.framework.run_test("greenlee", duration=1, frequency=2)

        self.assertEqual(result["attempt_count"], 2)
        self.assertEqual(
            [attempt["scheduled_offset_seconds"] for attempt in result["attempts"]],
            [0, 0.5],
        )
        self.assertEqual(result["missed_schedule_count"], 0)

    def test_simulated_error_is_recorded_as_partial_run(self):
        with patch(
            "src.testing.test_framework.request_current_from_ammeter",
            side_effect=("1 A", "3 A"),
        ):
            result = self.framework.run_test(
                "greenlee", count=3, error_every_n_attempts=2
            )

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["attempt_count"], 3)
        self.assertEqual(result["valid_sample_count"], 2)
        self.assertIn("ERROR:", result["measurements"][1])

    def test_timed_request_uses_remaining_window(self):
        with (
            patch("src.testing.test_framework.monotonic", return_value=0),
            patch(
                "src.testing.test_framework.request_current_from_ammeter",
                side_effect=TimeoutError("Measurement request timed out"),
            ) as request,
        ):
            result = self.framework.run_test("greenlee", duration=0.25, frequency=4)

        self.assertEqual(request.call_args.args[-1], 0.25)
        self.assertEqual(result["status"], "failed")
        self.assertIn("timed out", result["measurements"][0])

    def test_nonfinite_readings_are_logged_as_failed_attempts(self):
        with patch(
            "src.testing.test_framework.request_current_from_ammeter",
            side_effect=("nan A", "inf A", "3 A"),
        ):
            result = self.framework.run_test("greenlee", count=3)

        self.assertEqual(result["status"], "partial")
        self.assertEqual(result["valid_sample_count"], 1)
        self.assertEqual(result["statistics"]["mean"], 3)
        self.assertTrue(all(
            reading.startswith("ERROR: Invalid measurement")
            for reading in result["measurements"][:2]
        ))

    def test_large_run_keeps_exact_statistics_and_archives_attempts(self):
        values = count(1)
        with patch(
            "src.testing.test_framework.request_current_from_ammeter",
            side_effect=lambda *_: f"{next(values)} A",
        ):
            result = self.framework.run_test("greenlee", count=9000)

        report_path = Path(result["file"])
        report = json.loads(report_path.read_text())
        self.assertNotIn("measurements", report)
        self.assertTrue((report_path.parent / report["attempts_file"]).is_file())
        self.assertEqual(report["statistics"]["median"], 4500.5)
        self.assertAlmostEqual(report["statistics"]["mean"], 4500.5)
        self.assertAlmostEqual(
            report["statistics"]["standard_deviation"], (9000 * 9001 / 12) ** 0.5
        )
        attempts = iter_attempts(report, report_path.parent)
        self.assertEqual(next(attempts)["measurement"], "1 A")
        self.assertEqual(sum(1 for _ in attempts), 8999)

    def test_accuracy_error_is_calculated_per_sample(self):
        scale = self.config["accuracy_benchmark"]["synthetic_scale_a_per_unit"]["greenlee"]
        readings = (f"{9 / scale} A", f"{11 / scale} A")
        with patch(
            "src.testing.test_framework.request_current_from_ammeter",
            side_effect=readings,
        ):
            result = self.framework.run_test("greenlee", count=2)

        accuracy = result["accuracy"]
        self.assertAlmostEqual(accuracy["mean_error_a"], 0)
        self.assertAlmostEqual(accuracy["mean_absolute_error_a"], 1)
        self.assertAlmostEqual(accuracy["mean_absolute_percentage_error"], 10)


class RunnerChartTests(unittest.TestCase):
    def setUp(self):
        temporary = tempfile.TemporaryDirectory()
        self.addCleanup(temporary.cleanup)
        self.root = Path(temporary.name)
        self.config = load_config()
        self.config["results_directory"] = temporary.name

    def run_measurement(self, response="2 A"):
        with (
            patch("examples.run_tests.load_config", return_value=self.config),
            patch.object(sys, "argv", ["run_tests", "--ammeter", "greenlee"]),
            patch("src.testing.test_framework.request_current_from_ammeter", return_value=response),
            redirect_stdout(StringIO()),
            redirect_stderr(StringIO()) as stderr,
        ):
            return run_tests(), stderr.getvalue()

    def test_successful_run_saves_chart_beside_report(self):
        status, _ = self.run_measurement()
        report, = (self.root / "runs").glob("*.json")
        chart = self.root / "visualizations" / f"run-{report.stem}.png"
        self.assertEqual(status, 0)
        self.assertEqual(chart.read_bytes()[:8], b"\x89PNG\r\n\x1a\n")

    def test_yaml_controls_automatic_chart_generation(self):
        visualization = self.config["analysis"]["visualization"]
        visualization["enabled"] = False
        self.assertEqual(self.run_measurement()[0], 0)
        visualization.update(enabled=True, plot_types=["history", "accuracy"])
        self.assertEqual(self.run_measurement()[0], 0)
        self.assertFalse((self.root / "visualizations").exists())

    def test_failed_chart_preserves_report_and_measurement_status(self):
        with patch("src.testing.charts.save_readings_chart", side_effect=OSError("Disk full")):
            status, stderr = self.run_measurement()

        self.assertEqual(status, 0)
        self.assertIn("Disk full", stderr)
        report, = (self.root / "runs").glob("*.json")
        self.assertEqual(json.loads(report.read_text())["status"], "success")


if __name__ == "__main__":
    unittest.main()
