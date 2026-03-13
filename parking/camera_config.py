from pydantic import BaseModel, Field, computed_field
import platform
import cv2

class CameraConfig(BaseModel):
    index:           int  = 0
    flip_horizontal: bool = False
    flip_vertical:   bool = False
    label:           str  = "FRONT"

    @computed_field
    @property
    def backend(self) -> int:
        return cv2.CAP_DSHOW if platform.system() == "Windows" else 0