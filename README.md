# Ammeter Testing Framework

A Python test framework for the Greenlee, ENTES, and CIRCUTOR ammeter emulators. It collects a fixed number of readings or samples on a schedule, calculates summary statistics, and saves each test run as a JSON report with a unique ID and a text log.

## Quick start

Requires **Python 3.10 or later**. No external packages are needed. Run these commands from the repository root.

Start the emulators in one terminal and leave it running:

```sh
python main.py
```

In a second terminal, collect three readings from each meter, list the saved runs, and generate a Greenlee chart:

```sh
python -m examples.run_tests --count 3
python -m examples.show_results --list
python -m examples.visualize_results --ammeter greenlee
```

Open the generated `results/visualizations/greenlee.html` in a browser. Use `python3` in place of `python` if that is how Python is installed on your system. For timed sampling, error simulation, configuration, and report comparison, see the [full usage guide](README_SUBMISSION.md).

## Sample results

| Emulator | Unit | Example |
| --- | --- | --- |
| Greenlee | A | [Three-reading report](examples/sample_results/runs/fa3dbf15-c80d-480a-ae5d-23bd22000dbe.json) |
| ENTES | A | [Three-reading report](examples/sample_results/runs/3ad51915-f485-4165-8967-0eaf6a0205db.json) |
| CIRCUTOR | V·s | [Three-reading report](examples/sample_results/runs/8cce1380-611a-415a-8721-20ca9f12ef8b.json) |

Each report includes run settings, individual attempts, and the mean, median, sample standard deviation, minimum, and maximum when available. The optional accuracy comparison uses a simulated reference and synthetic scales. It cannot establish the accuracy of a physical meter.

## Tests

```sh
python -m unittest discover -s tests -v
```

## Exercise documentation

- [Exercise specification](Exam/ammeter-test-specification.md)
- [Fixes to the supplied source code](Exam/SOURCE_CODE_FIXES.md)
- [Implemented features and design decisions](Exam/IMPLEMENTED_FEATURES.md)
- [Original starter README](Exam/STARTER_README.md)
