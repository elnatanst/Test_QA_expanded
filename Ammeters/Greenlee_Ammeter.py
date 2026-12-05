from Ammeters.base_ammeter import AmmeterEmulatorBase
from src.utils.Utils import generate_random_float


class GreenleeAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        # Define the command to get the current from Greenlee
        return b'MEASURE_GREENLEE -get_measurement'

    def measure_current(self) -> float:
        voltage_range = self.measurement.get("voltage_v", (1.0, 10.0))
        resistance_range = self.measurement.get("resistance_ohm", (0.1, 100.0))
        voltage = generate_random_float(*voltage_range)
        resistance = generate_random_float(*resistance_range)
        current = voltage / resistance
        return current
