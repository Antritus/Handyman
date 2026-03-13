from pydantic import BaseModel
from typing import Literal


class CANConfig(BaseModel):
    interface:               str     = "socketcan"
    channel:                 str     = "can0"
    bitrate:                 int     = 500000
    timeout_seconds:         float   = 2.0
    pdc_sensors:             Literal["front", "rear", "both"] = "rear"
    reverse_on_startup:      bool    = False
    smoothing:               float   = 0.9
    overlay_speed_kmh:       int     = 15