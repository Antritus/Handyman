from pydantic import BaseModel
from typing import List, Tuple


class SensorConfig(BaseModel):
    # can, gpio, simulation
    source:               str                = "simulation"
    smoothing:            float              = 0.9
    gpio_pins:            List[Tuple[int, int]] = [
        (5,  6),
        (13, 19),
        (26, 20),
        (21, 16),
    ]
    gpio_max_distance_cm: int               = 200
    gpio_timeout_seconds: float             = 0.02