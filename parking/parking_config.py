from pydantic import BaseModel
from parking.beep.config   import BeepConfig
from parking.camera_config import CameraConfig
from parking.can.config    import CANConfig
from parking.sensor.config import SensorConfig


class ParkingConfig(BaseModel):
    debug:                bool  = False
    use_mouse_simulation: bool  = True
    reverse_on_startup:   bool  = False
    critical_distance_cm: int   = 30
    smoothing:            float = 0.9
    overlay_opacity:      float = 0.5
    red_border_alert:     bool  = True
    draw_guide_lines:     bool  = True
    draw_sensor_lines:    bool  = True
    draw_sensors:         bool  = True

    can:    CANConfig    = CANConfig()
    sensor: SensorConfig = SensorConfig()
    beep:   BeepConfig   = BeepConfig()
    camera: CameraConfig = CameraConfig()

    def __init__(self,
                 can:    CANConfig    = None,
                 sensor: SensorConfig = None,
                 beep:   BeepConfig   = None,
                 camera: CameraConfig = None,
                 **data):

        super().__init__(
            can    = can    or CANConfig(),
            sensor = sensor or SensorConfig(),
            beep   = beep   or BeepConfig(),
            camera = camera or CameraConfig(),
            **data
        )