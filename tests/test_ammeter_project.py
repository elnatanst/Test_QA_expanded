import copy
import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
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


if __name__ == "__main__":
    unittest.main()
