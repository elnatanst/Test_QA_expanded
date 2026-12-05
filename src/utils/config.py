import json
from pathlib import Path


def load_config(config_path=None):
    if config_path is None:
        config_path = Path(__file__).resolve().parents[2] / "config/config.json"
    with open(config_path, encoding="utf-8") as file:
        config = json.load(file)
    if not isinstance(config, dict):
        raise ValueError("Configuration must contain a JSON object")
    return config
