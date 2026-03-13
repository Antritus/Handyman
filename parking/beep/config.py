from pydantic import BaseModel, model_validator


class BeepConfig(BaseModel):
    disabled:             bool  = True
    start_distance_cm:    int   = 150
    critical_distance_cm: int   = 30
    frequency:            int   = 1000
    duration:             int   = 80
    sound_file:           str   = "parking/sounds/124905__greencouch__beeps-5.wav"

    @model_validator(mode="after")
    def check_distances(self):
        if self.critical_distance_cm >= self.start_distance_cm:
            raise ValueError(
                f"critical_distance_cm ({self.critical_distance_cm}) "
                f"must be less than start_distance_cm ({self.start_distance_cm})"
            )
        return self