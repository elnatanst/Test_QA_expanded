# Implemented Features

This note summarizes the work beyond the original source fixes listed in [SOURCE_CODE_FIXES.md](SOURCE_CODE_FIXES.md).

- **Measurement tests:** a shared framework runs any configured ammeter with a fixed count or timed sampling. It calculates the required statistics and a consistency measure.
- **Configuration:** settings are stored in `config/config.json`. Python reads JSON without PyYAML, so no YAML package is needed. The file controls devices, measurement ranges, sampling defaults, timeouts, the random seed, and the results folder. JSON is also a common format for exchanging settings with API tools; meter requests in this project still use TCP.
- **Reports and charts:** each run receives an ID, a JSON report, and a text log. Separate commands list, display, and compare saved runs, or create HTML charts.
- **Bonus behavior:** test failures can be simulated. The accuracy summary uses per-reading error and consistency statistics.

**Accuracy limitation:** the exercise provides no real calibration values or controlled reference measurements. The accuracy comparison is illustrative and cannot establish which physical meter is more accurate. CIRCUTOR reports `V·s`; its synthetic scale does not convert that result into a real current measurement.

The project uses Python's standard library, including `unittest`; no extra packages are required.
