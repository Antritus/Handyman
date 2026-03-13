from dash.config import DashConfig
from parking.parking_config import ParkingConfig


class Config:
    def __init__(self):
        self.dash_config    = DashConfig()
        self.parking_config = ParkingConfig()

