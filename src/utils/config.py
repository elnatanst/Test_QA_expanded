from pathlib import Path

import yaml

METRICS = ("mean", "median", "standard_deviation", "minimum", "maximum")
PLOT_TYPES = ("readings", "history", "accuracy")


def load_config(config_path=None):
    if config_path is None:
        config_path = Path(__file__).resolve().parents[2] / "config/config.yaml"
    with open(config_path, encoding="utf-8") as file:
        config = yaml.safe_load(file)
    if not isinstance(config, dict):
        raise ValueError("Configuration must contain a YAML mapping")
    analysis = config["analysis"]
    visualization = analysis["visualization"]
    if not isinstance(visualization["enabled"], bool):
        raise ValueError("analysis.visualization.enabled must be true or false")
    for key, values, allowed in (
        ("analysis.statistical_metrics", analysis["statistical_metrics"], METRICS),
        ("analysis.visualization.plot_types", visualization["plot_types"], PLOT_TYPES),
    ):
        if not isinstance(values, list) or any(value not in allowed for value in values):
            raise ValueError(f"{key} must be a list of names from {', '.join(allowed)}")
    return config
