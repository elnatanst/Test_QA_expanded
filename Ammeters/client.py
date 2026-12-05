import math
from socket import AF_INET, SOCK_STREAM, socket
from time import monotonic


def request_current_from_ammeter(port: int, command: bytes, host="localhost", timeout=3):
    deadline = monotonic() + timeout

    def remaining_time():
        remaining = deadline - monotonic()
        if remaining <= 0:
            raise TimeoutError("Measurement request timed out")
        return remaining

    with socket(AF_INET, SOCK_STREAM) as s:
        s.settimeout(remaining_time())
        s.connect((host, port))
        s.settimeout(remaining_time())
        s.sendall(command + b"\n")
        data = bytearray()
        while b"\n" not in data:
            s.settimeout(remaining_time())
            chunk = s.recv(1024)
            if not chunk:
                break
            data.extend(chunk)
    if b"\n" not in data:
        return "ERROR: Incomplete measurement response"
    return data.split(b"\n", 1)[0].decode("utf-8").strip()


def parse_measurement(measurement, unit):
    try:
        value, response_unit = measurement.split()
        value = float(value)
    except (AttributeError, TypeError, ValueError):
        return None
    if response_unit == unit and math.isfinite(value):
        return value
    return None
