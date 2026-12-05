# What the Ammeter Framework Implements

The starter project on `main` supplied three TCP emulators and a stub for the test framework. The submission turns them into a tool that runs tests, analyzes readings, and saves results for later comparison. It keeps the original Greenlee, ENTES, and CIRCUTOR measurement formulas. See [Source code fixes](SOURCE_CODE_FIXES.md) for the changes that made the starter code work.

## Follow one test run

After starting the emulators using the [quick start](../README.md#quick-start), run a short Greenlee test with one deliberately failed attempt:

```sh
python -m examples.run_tests --ammeter greenlee --duration 0.6 --frequency 5 --simulate-error-every 2
```

The target schedule is **0.0, 0.2, and 0.4 seconds**. Under normal local conditions, the first and third requests return readings and the second logs a simulated error. The run is marked **partial**. Its statistics use the two valid readings, and the report keeps all three attempts with their scheduled and actual start times.

The same runner can take a fixed number of readings from one meter or all three. In timed mode it uses a monotonic clock, limits each request to the time remaining, and records missed slots if a response runs late.

## How the implementation meets the assignment

| Requirement | What you can see in the submission |
| --- | --- |
| Unified interface | [One test method](../src/testing/test_framework.py) serves all three meters. The meter name selects its TCP command, unit, and model settings. Every run uses the same summary format. |
| Configurable sampling | Use a fixed count or set both duration and frequency. [YAML defaults](../config/config.yaml) keep the ports, commands, timeouts, model settings, and random seed in one place. |
| Statistical analysis | The report includes mean, median, sample standard deviation, minimum, and maximum. Failed or invalid readings stay in the run history and are excluded from the calculations. |
| Saved results and comparison | Each run gets a unique ID, a JSON report, and a text log. The [results CLI](../examples/show_results.py) lists runs, retrieves a report by ID, and compares saved runs for the same meter. See the [three sample reports](../README.md#sample-results). |
| Error handling | A run is **successful** when every attempt returns a valid reading and no slots are missed, **partial** when it contains valid readings and a failure or missed slot, and **failed** when it has zero valid readings. Failed runs still produce reports, and the runner exits with status 1 if any selected meter fails. |

## Handling larger workloads

Attempts are written to SQLite during collection. NumPy analyzes valid readings in batches and SQLite sorts on disk for the exact median. Small reports include the attempts in JSON for convenient inspection. Large reports keep a compact JSON summary and a companion SQLite file. Historical comparisons read the summaries without opening the attempt databases. pandas aggregates the historical benchmarks and exports comparison tables, while Matplotlib limits the number of readings and runs drawn in a chart. [The usage guide](../README_SUBMISSION.md) explains how to retrieve the full data.

## Bonus features

- **Charts and consistency.** By default the runner saves a PNG after each meter run with valid readings. The [saved-results visualizer](../examples/visualize_results.py) can re-create that chart, overlay recent runs, or plot benchmark comparisons. The coefficient of variation expresses sample standard deviation relative to the absolute mean, so users can compare relative spread across runs.
- **Simulated accuracy.** Each scaled reading is compared with a configured reference current. The summary uses mean absolute percentage error so readings above and below the reference cannot cancel each other out. Historical summaries distinguish reference currents, units, and synthetic scales before ranking results.
- **Repeatable checks.** Run settings live in YAML, the seed makes readings repeatable for the same request order, and error simulation exercises failure handling without stopping an emulator.

The accuracy comparison is illustrative. The exercise supplies no calibrated reference measurements, and CIRCUTOR’s original formula yields volt-seconds (`V·s`). Its synthetic scale cannot establish physical accuracy or reliability.

## Verification

Thirteen automated tests cover the three models, sampling and timeouts, reports and logs, failure handling, exact statistics for a 9,000-attempt run, and automatic chart creation and failure handling. Live TCP checks on macOS verified all three emulators, a timed partial run, and a 4,000-reading run with attempt retrieval, CSV export, and PNG charts. A separate storage and analysis check processed 100,000 synthetic readings and summarized 5,001 saved reports. Those numbers describe the tested workloads. Live throughput depends on TCP response times, and large runs need disk space for their attempts and logs.

The project requires Python 3.10 or later. See the [usage guide](../README_SUBMISSION.md) for setup and commands.
