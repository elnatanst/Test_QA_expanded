# Ammeter Exercise — Project Guide

Use this page to find the project instructions and short implementation notes.

## Documents

- [README_SUBMISSION.md](README_SUBMISSION.md) — commands for starting the emulators, running measurements, and viewing results.
- [SOURCE_CODE_FIXES.md](Exam/SOURCE_CODE_FIXES.md) — original source-code problems and how they were fixed.
- [IMPLEMENTED_FEATURES.md](Exam/IMPLEMENTED_FEATURES.md) — brief summary of the other implementation work.
- [Exercise requirements](Exam/ammeter-test-specification.md) — the original assignment.

## Sample results

The [README sample table](README.md#sample-results) links to one 24-reading JSON report and one PNG chart for each emulator, plus a chart comparing their simulated benchmarks.

## Automated checks

Install the dependencies using the [quick start](README.md#quick-start), then run the test suite from the project folder:

```sh
python -m unittest discover -s tests -v
```
