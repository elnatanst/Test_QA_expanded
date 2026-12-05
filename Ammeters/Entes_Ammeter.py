from Ammeters.base_ammeter import AmmeterEmulatorBase
from src.utils.Utils import generate_random_float


class EntesAmmeter(AmmeterEmulatorBase):
    @property
    def get_current_command(self) -> bytes:
        # Define the command to get the current from ENTES
        return b'MEASURE_ENTES -get_data'

    def measure_current(self) -> float:
        field_range = self.measurement.get("magnetic_field_t", (0.01, 0.1))
        calibration_range = self.measurement.get("calibration_a_per_t", (500, 2000))
        magnetic_field = generate_random_float(*field_range)
        calibration_factor = generate_random_float(*calibration_range)
        current = magnetic_field * calibration_factor
        return current
