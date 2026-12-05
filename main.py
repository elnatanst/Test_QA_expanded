from queue import Empty, Queue
import random
import sys
import threading

from Ammeters.Circutor_Ammeter import CircutorAmmeter
from Ammeters.Entes_Ammeter import EntesAmmeter
from Ammeters.Greenlee_Ammeter import GreenleeAmmeter
from src.utils.config import load_config


def run_greenlee_emulator(config):
    settings = config["ammeters"]["greenlee"]
    GreenleeAmmeter(
        port=settings["port"],
        command=settings["command"],
        host=config["host"],
        timeout=config["server_timeout_seconds"],
        unit=settings["unit"],
        measurement=settings["measurement"],
    ).start_server()


def run_entes_emulator(config):
    settings = config["ammeters"]["entes"]
    EntesAmmeter(
        port=settings["port"],
        command=settings["command"],
        host=config["host"],
        timeout=config["server_timeout_seconds"],
        unit=settings["unit"],
        measurement=settings["measurement"],
    ).start_server()


def run_circutor_emulator(config):
    settings = config["ammeters"]["circutor"]
    CircutorAmmeter(
        port=settings["port"],
        command=settings["command"],
        host=config["host"],
        timeout=config["server_timeout_seconds"],
        unit=settings["unit"],
        measurement=settings["measurement"],
    ).start_server()


def main():
    config = load_config()
    random.seed(config["random_seed"])
    failures = Queue()

    def run_emulator(name, start_emulator):
        try:
            start_emulator(config)
        except OSError as error:
            failures.put(f"{name} server failed: {error}")

    for name, start_emulator in (
        ("Greenlee", run_greenlee_emulator),
        ("ENTES", run_entes_emulator),
        ("CIRCUTOR", run_circutor_emulator),
    ):
        threading.Thread(
            target=run_emulator, args=(name, start_emulator), daemon=True
        ).start()
    try:
        # A short timeout keeps Ctrl+C responsive on Windows.
        while True:
            try:
                failure = failures.get(timeout=0.2)
            except Empty:
                continue
            print(failure, file=sys.stderr)
            return 1
    except KeyboardInterrupt:
        print("Stopping ammeter servers.")
        return 0


if __name__ == "__main__":
    raise SystemExit(main())
