import logging
from pathlib import Path
import sys


class TestLogger:
    def __init__(self, test_name, results_directory="results"):
        self._test_name = test_name
        self._results_directory = results_directory
        self.logger = self._setup_logger()

    def _setup_logger(self):
        log_dir = Path(self._results_directory) / "logs"
        log_dir.mkdir(parents=True, exist_ok=True)

        logger = logging.Logger(f"test_{self._test_name}")
        logger.setLevel(logging.DEBUG)
        logger.propagate = False

        formatter = logging.Formatter(
            "%(asctime)s [%(levelname)s] %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
        file_handler = logging.FileHandler(
            log_dir / f"{self._test_name}.log", encoding="utf-8"
        )
        terminal_handler = logging.StreamHandler(sys.stdout)
        terminal_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        terminal_handler.setFormatter(formatter)
        logger.addHandler(file_handler)
        logger.addHandler(terminal_handler)
        return logger

    def close(self):
        for handler in self.logger.handlers[:]:
            self.logger.removeHandler(handler)
            handler.close()

    def info(self, message):
        self.logger.info(message)

    def error(self, message):
        self.logger.error(message)

    def debug(self, message):
        self.logger.debug(message)

    def warning(self, message):
        self.logger.warning(message)
