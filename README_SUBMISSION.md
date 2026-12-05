# Ammeter Testing Framework Usage Guide

For the quick start, sample reports, and exercise documentation, see the [repository README](README.md).

## Run tests and view results

### 1. Start the ammeter servers

Use Python 3.10 or later. Install the dependencies in the Python environment you will use in both terminals, then start the servers from the project folder:

```sh
python -m pip install -r requirements.txt
python main.py
```

Greenlee listens on port `5000`, ENTES on `5001`, and CIRCUTOR on `5002`. If a server cannot bind its port, the app names the affected meter and exits with status 1. Open a second terminal in the project folder for the commands below. If your system uses `python3` instead of `python`, replace `python` with `python3` in the commands.

### 2. Run measurements

```sh
python -m examples.run_tests --help
```

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `--ammeter` | `all`, `greenlee`, `entes`, `circutor` | `all` | Run every ammeter or select one. |
| `--count` | Integer | `1` | Number of attempts per selected ammeter in fixed-count mode. Values below `1` are treated as `1`. |
| `--duration` | Positive seconds | Not set | Run timed sampling for this duration. Must be used with `--frequency`. |
| `--frequency` | Positive readings per second (Hz) | Not set | Target sampling rate. Must be used with `--duration`. |
| `--simulate-error-every` | Non-negative integer | `0` | Make every Nth attempt fail to demonstrate error handling; `0` disables simulation. |

Examples:

```sh
# One reading from each ammeter
python -m examples.run_tests

# Three readings from Greenlee only
python -m examples.run_tests --ammeter greenlee --count 3

# Greenlee timed for five seconds, targeting two readings per second
python -m examples.run_tests --ammeter greenlee --duration 5 --frequency 2

# Timed run for all three ammeters
python -m examples.run_tests --duration 5 --frequency 2
```

When `--duration` and `--frequency` are supplied, timed sampling is used instead of `--count`. The first reading is requested immediately. If a request runs past a scheduled slot, the sampler skips that slot and records it in `missed_schedule_count`. Each TCP request uses the smaller of the configured client timeout and the time remaining in the sampling window. Ammeters run one after another. Responses and summary statistics are printed; errors are kept in the report but excluded from statistics. A statistic that cannot be calculated is shown as `N/A`. The runner saves reports for all selected meters and exits with status 1 if any run has zero valid readings. A partial run has valid readings and at least one failed or missed attempt and does not by itself make the command exit with status 1.

Each selected ammeter run saves a JSON report and a text log. The JSON filename without `.json` is the run ID. Reports include the meter, unit, timing, status, and statistics. Up to 1,024 attempts are included directly in the JSON for easy inspection. Larger runs save attempts in a companion `RUN_ID.sqlite3` file under `results/runs/`. Keep it alongside the JSON report to retrieve or chart individual readings.

Attempts are written to disk during collection. NumPy calculates the statistics in batches, and SQLite calculates the exact median using a disk-backed sort. The text log under `results/logs/` records every attempt. The terminal prints individual readings for small runs and a summary for large ones.

### 3. View results in the CLI

```sh
python -m examples.show_results --help
```

Choose exactly one option:

| Option | What it shows |
| --- | --- |
| `--list` | All saved run IDs, ammeters, units, statuses, and finish times. |
| `--run-id ID` | The JSON report for one run. Add `--attempts` to stream individual attempts as JSON Lines. |
| `--compare AMMETER` | A table comparing every saved run for `greenlee`, `entes`, or `circutor`, including finish time, unit, and statistics. Add `--csv FILE` to write the comparison as CSV. |
| `--accuracy` | Summary of saved simulated accuracy and consistency results, grouped by ammeter. |

Run a measurement first, then list the saved reports:

```sh
python -m examples.show_results --list
```

Copy a run ID from the list and replace `RUN_ID` in the examples below:

```sh
python -m examples.show_results --run-id RUN_ID
python -m examples.show_results --run-id RUN_ID --attempts
python -m examples.show_results --compare greenlee
python -m examples.show_results --compare greenlee --csv greenlee.csv
python -m examples.show_results --accuracy
```

### 4. View results as a chart

With the default YAML settings, the runner writes a PNG for each completed meter run with valid readings. It prints the path after saving the report. Rendering happens after that run's sampling has finished. A rendering error is printed separately and the saved report remains available.

To re-create a chart from a saved run or generate a chart across runs, use:

```sh
python -m examples.visualize_results --help
```

Choose exactly one option:

| Option | What it charts | Output file |
| --- | --- | --- |
| `--run-id ID` | The valid samples from one saved run. | `results/visualizations/run-ID.png` by default. |
| `--ammeter NAME` | Up to the 20 most recent runs with valid readings for the selected meter, shown in different colors. | `results/visualizations/NAME.png` by default. |
| `--accuracy` | A grouped chart of simulated mean absolute percentage error and coefficient of variation. | `results/visualizations/accuracy.png` by default. |

Use the same run ID as above to re-create an individual chart:

```sh
python -m examples.visualize_results --run-id RUN_ID
python -m examples.visualize_results --ammeter greenlee
python -m examples.visualize_results --accuracy
```

If an ammeter’s saved runs use different units, chart an individual run with `--run-id`. The accuracy table and chart group runs by reference current and show separate rows or bars for each meter’s saved unit and synthetic scale. The table omits a ranking when a meter has multiple settings for the same reference.

The command prints the PNG path. The horizontal axis shows the original valid-reading number, with up to 2,000 evenly spaced plotted points per run. The plot uses the saved unit. The point limit applies only to charts. To compare the simulated accuracy and consistency results, use `python -m examples.show_results --accuracy` or `python -m examples.visualize_results --accuracy`.

The client sends the command configured for each device. These are the default commands and model settings; the `measurement` ranges can be changed in `config/config.yaml`:

| Device | Port | Command | Measurement model | Unit |
| --- | ---: | --- | --- | --- |
| Greenlee | 5000 | `MEASURE_GREENLEE -get_measurement` | random voltage `1–10 V` divided by random resistance `0.1–100 Ω` | A |
| ENTES | 5001 | `MEASURE_ENTES -get_data` | random field `0.01–0.1 T` times calibration `500–2000 A/T` | A |
| CIRCUTOR | 5002 | `MEASURE_CIRCUTOR -get_measurement -current` | ten random `0.1–1.0 V` samples times one random `0.001–0.01 s` interval | V·s |

The old base class reseeded Python's shared random generator from the current time whenever an emulator was created, so results changed between starts and the last server constructor could reset the sequence. The fix is to remove that per-device reseeding and seed once from `config/config.yaml` in `main.py`, before starting any server. With the same seed and request order, restarting the app reproduces the same values. The runner groups its output by device. If the first command after starting the servers is `python -m examples.run_tests`, the default seed and settings produce these first readings:

```text
greenlee:
  2.5994410876254186 A
entes:
  29.012062516217437 A
circutor:
  0.03307688736764009 V·s
```

Greenlee and ENTES report amperes. CIRCUTOR's current formula produces volt-seconds, so its result is labeled `V·s`.

The accuracy comparison uses the reference current and synthetic scale values in `config/config.yaml`. These are example assumptions for comparing the emulator models, not real instrument calibrations. The comparison demonstrates the analysis method but cannot establish which physical ammeter is more accurate. Use validated reference measurements and calibration values before making real accuracy claims. The CIRCUTOR emulator reports `V·s`; its synthetic scale does not convert that raw result into a calibrated current measurement.

## TCP request and response

Each command is sent as a UTF-8 line ending in `\n`. TCP is a stream, so the server reads chunks until it sees the newline. Without it, the server could wait indefinitely because it cannot tell whether more bytes will arrive. The server waits up to two seconds by default for each chunk. If a request ends or times out without a newline, the server returns `ERROR: Incomplete command; newline required` when the connection is still writable. An unknown complete command receives `ERROR: Unknown command`.

The server enables `SO_REUSEADDR` before binding its ports so it can restart promptly after shutdown.

## Configuration and limitations

Configuration is stored in `config/config.yaml`. Edit this file to change the host, each ammeter's port, command or unit, the server and client timeouts, random seed, default test settings, results folder, or illustrative benchmark values. Under each ammeter's `measurement` settings, you can also adjust the input ranges; CIRCUTOR's `sample_count` is configurable there too. Restart the server after changing server or emulator settings. Reports, logs, and charts use subfolders inside `results_directory`. PyYAML loads the configuration, NumPy computes statistics in batches, pandas aggregates historical results and exports CSV, and Matplotlib generates PNG charts.

The measurement settings are:

| Ammeter | Configurable measurement values |
| --- | --- |
| Greenlee | `voltage_v`, `resistance_ohm` (each is `[minimum, maximum]`) |
| ENTES | `magnetic_field_t`, `calibration_a_per_t` (each is `[minimum, maximum]`) |
| CIRCUTOR | `voltage_v`, `time_step_seconds` (ranges), and `sample_count` |

Under `analysis`, `statistical_metrics` selects the reported statistics. The default includes all five metrics requested in the assignment. Set `visualization.enabled` to control chart generation. The `readings` type enables automatic charts and the saved-run chart command. The `history` and `accuracy` types enable their respective saved-results chart commands.

The accuracy and consistency bonus is a simulated comparison using an illustrative 10 A reference and example scales in the configuration. The exercise does not provide calibration values or controlled reference measurements, so this result cannot establish real-world accuracy or identify the most accurate physical meter. A valid physical comparison needs equivalent inputs and verified calibration values for each meter.

## Run the project checks

After installing the dependencies, run the automated checks from the repository root. They use Python's built-in `unittest` and start no live TCP servers:

```sh
python -m unittest discover -s tests -v
```
