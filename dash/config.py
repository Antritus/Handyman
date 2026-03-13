from pydantic import BaseModel
from parking.camera_config import CameraConfig
from parking.parking_config import ParkingConfig


class DashConfig(BaseModel):
    front_parking_config:             ParkingConfig = ParkingConfig(
                                                camera = CameraConfig(
                                                    index           = 0,
                                                    flip_horizontal = False,
                                                    label           = "FRONT"
                                                )
                                             )
    rear_parking_config:              ParkingConfig = ParkingConfig(
                                                camera = CameraConfig(
                                                    index           = 1,
                                                    flip_horizontal = True,
                                                    label           = "REAR"
                                                )
                                             )

    camera_switch_pin:        int  = 18
    front_overlay_button_pin: int  = 24
    fullscreen:               bool = False

    def __init__(self,
                 front_camera: ParkingConfig = None,
                 rear_camera:  ParkingConfig = None,
                 **data):

        super().__init__(
            front_parking_config = front_camera or ParkingConfig(
                               camera = CameraConfig(
                                   index           = 0,
                                   flip_horizontal = False,
                                   label           = "FRONT"
                               )
                           ),
            rear_parking_config  = rear_camera or ParkingConfig(
                               camera = CameraConfig(
                                   index           = 1,
                                   flip_horizontal = True,
                                   label           = "REAR"
                               )
                           ),
            **data
        )