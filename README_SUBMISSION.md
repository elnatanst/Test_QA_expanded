# Ammeter Testing Framework Usage Guide

For the quick start, sample reports, and exercise documentation, see the [repository README](README.md).

## Run tests and view results

### 1. Start the ammeter servers

Use Python 3.10 or later. From the project folder, start the servers and leave this terminal open:

```sh
python main.py
```

Greenlee listens on port `5000`, ENTES on `5001`, and CIRCUTOR on `5002`. If a server cannot bind its port, the app names the affected meter and exits with status 1. Open a second terminal in the project folder for the commands below. If your system uses `python3` instead of `python`, replace `python` with `python3` in the commands.

### 2. Run measurements

```sh
python -m examples.run_tests [options]
```

| Option | Values | Default | Meaning |
| --- | --- | --- | --- |
| `--ammeter` | `all`, `greenlee`, `entes`, `circutor` | `all` | Run every ammeter or select one. |
| `--count` | Integer | `1` | Number of readings per selected ammeter. Values below `1` are treated as `1`. |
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

Each selected ammeter run is saved as one JSON file under `results/runs/` by default. A run ID is the JSON filename without `.json`. The report includes the ammeter, unit, start and finish times, status, readings, and statistics. The runner prints the saved path and ID.

Each run also prints its log messages and writes them to a plain-text log at `results/logs/RUN_ID.log` by default. The log records the run settings, each attempt and its result, and the final status. It helps investigate a failed or partial run; the JSON report remains the structured result.

### 3. View results in the CLI

```sh
python -m examples.show_results [option]
```

Choose exactly one option:

| Option | What it shows |
| --- | --- |
| `--list` | All saved run IDs, ammeters, units, statuses, and finish times. |
| `--run-id ID` | The complete JSON report for one run. |
| `--compare AMMETER` | A table comparing every saved run for `greenlee`, `entes`, or `circutor`, including finish time, unit, and statistics. |
| `--accuracy` | Summary of saved simulated accuracy and consistency results, grouped by ammeter. |

Examples:

```sh
python -m examples.show_results --list
python -m examples.show_results --run-id 93113654-2a46-40f4-9298-4c62937fc045
python -m examples.show_results --compare greenlee
python -m examples.show_results --accuracy
```

### 4. View results as a chart

```sh
python -m examples.visualize_results [option]
```

Choose exactly one option:

| Option | What it charts | Output file |
| --- | --- | --- |
| `--run-id ID` | The valid samples from one saved run. | `results/visualizations/run-ID.html` by default. |
| `--ammeter NAME` | All saved runs for `greenlee`, `entes`, or `circutor`; runs are ordered by finish time and shown in different colors. | `results/visualizations/NAME.html` by default. |
| `--accuracy` | A grouped chart of simulated mean absolute percentage error and coefficient of variation. | `results/visualizations/accuracy.html` by default. |

Examples:

```sh
python -m examples.visualize_results --run-id 93113654-2a46-40f4-9298-4c62937fc045
python -m examples.visualize_results --ammeter greenlee
python -m examples.visualize_results --accuracy
```

If an ammeter’s saved runs use different units, chart an individual run with `--run-id`. The accuracy table and chart group runs by reference current and show separate rows or bars for each meter’s saved unit and synthetic scale. The table omits a ranking when a meter has multiple settings for the same reference.

The command prints the output path. Open that HTML file in a browser. The horizontal axis is the sample number; the plotted values use the ammeter's saved unit. The visualizer reads the existing JSON reports and uses only Python's standard library. To compare the simulated accuracy and consistency results, use `python -m examples.show_results --accuracy` or `python -m examples.visualize_results --accuracy`.

The client sends the command configured for each device. These are the default commands and model settings; the `measurement` ranges can be changed in `config/config.json`:

| Device | Port | Command | Measurement model | Unit |
| --- | ---: | --- | --- | --- |
| Greenlee | 5000 | `MEASURE_GREENLEE -get_measurement` | random voltage `1–10 V` divided by random resistance `0.1–100 Ω` | A |
| ENTES | 5001 | `MEASURE_ENTES -get_data` | random field `0.01–0.1 T` times calibration `500–2000 A/T` | A |
| CIRCUTOR | 5002 | `MEASURE_CIRCUTOR -get_measurement -current` | ten random `0.1–1.0 V` samples times one random `0.001–0.01 s` interval | V·s |

The old base class reseeded Python's shared random generator from the current time whenever an emulator was created, so results changed between starts and the last server constructor could reset the sequence. The fix is to remove that per-device reseeding and seed once from `config/config.json` in `main.py`, before starting any server. With the same seed and request order, restarting the app reproduces the same values. The runner groups its output by device. With the default count, the first readings are:

```text
greenlee:
  2.5994410876254186 A
entes:
  29.012062516217437 A
circutor:
  0.03307688736764009 V·s
```

Greenlee and ENTES report amperes. CIRCUTOR's current formula produces volt-seconds, so its result is labeled `V·s`.

The accuracy comparison uses the reference current and synthetic scale values in `config/config.json`. These are example assumptions for comparing the emulator models, not real instrument calibrations. The comparison demonstrates the analysis method but cannot establish which physical ammeter is more accurate. Use validated reference measurements and calibration values before making real accuracy claims. The CIRCUTOR emulator reports `V·s`; its synthetic scale does not convert that raw result into a calibrated current measurement.

## TCP request and response

Each command is sent as a UTF-8 line ending in `\n`. TCP is a stream, so the server reads chunks until it sees the newline. Without it, the server could wait indefinitely because it cannot tell whether more bytes will arrive. The configured receive timeout bounds the wait (two seconds by default); an incomplete request receives `ERROR: Incomplete command; newline required`. An unknown complete command receives `ERROR: Unknown command`.

The server enables `SO_REUSEADDR` before binding its ports so it can restart promptly after shutdown.

## Configuration and limitations

Configuration is stored in `config/config.json`. Edit this file to change the host, each ammeter's port, command or unit, the server and client timeouts, random seed, default test settings, results folder, or illustrative benchmark values. Under each ammeter's `measurement` settings, you can also adjust the input ranges; CIRCUTOR's `sample_count` is configurable there too. Restart the server after changing server or emulator settings. Reports, logs, and charts use subfolders inside `results_directory`. The app uses only Python's standard library; no packages need to be installed.

The measurement settings are:

| Ammeter | Configurable measurement values |
| --- | --- |
| Greenlee | `voltage_v`, `resistance_ohm` (each is `[minimum, maximum]`) |
| ENTES | `magnetic_field_t`, `calibration_a_per_t` (each is `[minimum, maximum]`) |
| CIRCUTOR | `voltage_v`, `time_step_seconds` (ranges), and `sample_count` |

The app provides the three emulators, fixed-count and time-based sampling, the required statistics, JSON result storage, saved-run comparison, error simulation, and optional HTML visualizations. JSON files remain the saved records; the HTML files are generated from them and can be recreated at any time.

The accuracy and consistency bonus is a simulated comparison using an illustrative 10 A reference and example scales in the configuration. The exercise does not provide calibration values or controlled reference measurements, so this result cannot establish real-world accuracy or identify the most accurate physical meter. A valid physical comparison needs equivalent inputs and verified calibration values for each meter.

### 5. Run the project checks

The automated checks use Python's built-in `unittest`:

```sh
python -m unittest discover -s tests -v
```
