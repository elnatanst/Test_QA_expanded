# Ammeter Exercise — Project Guide

Use this page to find the project instructions and short implementation notes.

## Documents

- [README_SUBMISSION.md](README_SUBMISSION.md) — commands for starting the emulators, running measurements, and viewing results.
- [SOURCE_CODE_FIXES.md](Exam/SOURCE_CODE_FIXES.md) — original source-code problems and how they were fixed.
- [IMPLEMENTED_FEATURES.md](Exam/IMPLEMENTED_FEATURES.md) — brief summary of the other implementation work.
- [Exercise requirements](Exam/ammeter-test-specification.md) — the original assignment.

## Sample reports

Each sample is one run from the local emulator, with three measurements:

- [Greenlee sample report](examples/sample_results/runs/fa3dbf15-c80d-480a-ae5d-23bd22000dbe.json)
- [ENTES sample report](examples/sample_results/runs/3ad51915-f485-4165-8967-0eaf6a0205db.json)
- [CIRCUTOR sample report](examples/sample_results/runs/8cce1380-611a-415a-8721-20ca9f12ef8b.json)

These are example reports from the emulator, not measurements from physical ammeters.

## Automated checks

Run the built-in test suite from the project folder:

```sh
python -m unittest discover -s tests -v
```
