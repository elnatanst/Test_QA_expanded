import socket
from abc import ABC, abstractmethod

NotImplementedErrorMsg = "Subclasses must implement this property."

class AmmeterEmulatorBase(ABC):
    unit = "A"

    def __init__(self, port: int, command=None, host="localhost", timeout=2, unit=None, measurement=None):
        self.port = port
        self.command = command.encode("utf-8") if isinstance(command, str) else command
        self.host = host
        self.timeout = timeout
        if unit is not None:
            self.unit = unit
        self.measurement = measurement or {}

    def start_server(self):
        """
        Starts the server to listen for client requests.
        The server will run indefinitely, handling one client request at a time.
        """
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            s.bind((self.host, self.port))
            s.listen()
            print(f"{self.__class__.__name__} is running on port {self.port}")
            while True:
                conn, addr = s.accept()
                with conn:
                    print(f"Connected by {addr}")
                    conn.settimeout(self.timeout)
                    data = b""
                    try:
                        while b"\n" not in data:
                            chunk = conn.recv(1024)
                            if not chunk:
                                break
                            data += chunk
                    except socket.timeout:
                        pass
                    except ConnectionResetError:
                        # Close this client and keep the server ready for the next one.
                        continue
                    if b"\n" not in data:
                        response = "ERROR: Incomplete command; newline required\n"
                    elif data.split(b"\n", 1)[0].strip() == (self.command or self.get_current_command):
                        try:
                            current = self.measure_current()
                            response = f"{current} {self.unit}\n"
                        except Exception as error:
                            print(f"Measurement failed: {error}")
                            response = "ERROR: Measurement failed\n"
                    else:
                        response = "ERROR: Unknown command\n"
                    try:
                        conn.sendall(response.encode("utf-8"))
                    except OSError:
                        pass

    @property
    @abstractmethod
    def get_current_command(self) -> bytes:
        """
        This property must be implemented by each subclass to provide the specific
        command to get the current measurement.
        """
        raise NotImplementedError(NotImplementedErrorMsg)

    @abstractmethod
    def measure_current(self) -> float:
        """
        This method must be implemented by each subclass to provide the specific
        logic for current measurement.
        """
        raise NotImplementedError(NotImplementedErrorMsg)

