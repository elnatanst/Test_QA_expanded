"""Render saved measurements without loading the whole run into memory."""

import math
from itertools import islice
from tempfile import NamedTemporaryFile
from pathlib import Path

from matplotlib.backends.backend_agg import FigureCanvasAgg
from matplotlib.figure import Figure

from Ammeters.client import parse_measurement
from src.testing.run_data import iter_attempts

MAX_POINTS = 2000


def sample_readings(report, reports_directory):
    stride = max(1, math.ceil(report["valid_sample_count"] / MAX_POINTS))
    values = (
        value for attempt in iter_attempts(report, reports_directory)
        if (value := parse_measurement(attempt["measurement"], report["unit"])) is not None
    )
    return list(islice(enumerate(values, start=1), 0, None, stride))


def save_readings_chart(reports, reports_directory, output):
    units = {report["unit"] for report in reports}
    if len(units) > 1:
        raise ValueError("Saved runs use different units. Use --run-id to chart one run.")

    figure = Figure(figsize=(9, 5), layout="constrained")
    axes = figure.subplots()
    for report in reports:
        points = sample_readings(report, reports_directory)
        if points:
            x, y = zip(*points)
            axes.plot(x, y, marker="." if len(points) < 100 else None, label=report["run_id"][:8])
    if not axes.has_data():
        raise ValueError("No saved measurements found")
    axes.set(
        title=f"{reports[0]['device'].title()} readings",
        xlabel=f"Valid reading number (up to {MAX_POINTS:,} points per run)",
        ylabel=reports[0]["unit"],
    )
    axes.legend(title="Run ID prefix", fontsize="small", ncols=2)
    save_png(figure, output)


def save_png(figure, output):
    output.parent.mkdir(parents=True, exist_ok=True)
    FigureCanvasAgg(figure)
    with NamedTemporaryFile(dir=output.parent, suffix=".png", delete=False) as file:
        temporary = Path(file.name)
    try:
        figure.savefig(temporary, dpi=150)
        temporary.replace(output)
    finally:
        temporary.unlink(missing_ok=True)
