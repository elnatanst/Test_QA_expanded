from Ammeters.base_ammeter import AmmeterEmulatorBase
from src.utils.Utils import generate_random_float


class CircutorAmmeter(AmmeterEmulatorBase):
    unit = "V·s"

    @property
    def get_current_command(self) -> bytes:
        # Define the command to get the current from CIRCUTOR
        return b'MEASURE_CIRCUTOR -get_measurement -current'

    def measure_current(self) -> float:
        num_samples = self.measurement.get("sample_count", 10)
        voltage_range = self.measurement.get("voltage_v", (0.1, 1.0))
        time_range = self.measurement.get("time_step_seconds", (0.001, 0.01))
        time_step = generate_random_float(*time_range)
        voltages = [generate_random_float(*voltage_range) for _ in range(num_samples)]
        current = sum(v * time_step for v in voltages)
        return current
