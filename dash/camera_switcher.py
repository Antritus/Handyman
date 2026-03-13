import cv2
import threading


class CameraSwitcher:

    FRONT = 0
    REAR  = 1

    def __init__(self, config):
        self.config         = config
        self._lock          = threading.Lock()
        self.active        = self.FRONT
        self._pre_reverse   = self.FRONT   # camera to return to after reverse
        self._cameras       = {}
        self._gpio          = self._setup_gpio()
        self._open_cameras()
        self._gpio_front = self._setup_front_button()
        self._front_button_callback = None  # set by Dash after init

    def set_front_button_callback(self, cb):
        self._front_button_callback = cb

    # ── Camera setup ───────────────────────────────────────────────────────────
    def _open_cameras(self):
        for cam_id, cam_config in [
            (self.FRONT, self.config.front_parking_config),
            (self.REAR, self.config.rear_parking_config),
        ]:
            cap = cv2.VideoCapture(cam_config.camera.index, cam_config.camera.backend)
            self._cameras[cam_id] = cap
            status = "✅" if cap.isOpened() else "⚠️ "
            print(f"  {status} {cam_config.camera.label} camera (index {cam_config.camera.index})")

    def _apply_flip(self, frame, cam_config):
        c = cam_config.camera  # ParkingConfig → CameraConfig
        if c.flip_horizontal and c.flip_vertical:
            return cv2.flip(frame, -1)
        elif c.flip_horizontal:
            return cv2.flip(frame, 1)
        elif c.flip_vertical:
            return cv2.flip(frame, 0)
        return frame

    # ── GPIO setup ─────────────────────────────────────────────────────────────
    def _setup_gpio(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            GPIO.setup(self.config.camera_switch_pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.add_event_detect(
                self.config.camera_switch_pin,
                GPIO.FALLING,
                callback=lambda ch: self.toggle(),
                bouncetime=300
            )
            print(f"✅ Camera switch button ready — GPIO{self.config.camera_switch_pin}")
            return GPIO
        except Exception as e:
            print(f"⚠️  GPIO not available ({e}) — use keyboard to switch")
            return None

    # ── Switching ──────────────────────────────────────────────────────────────
    def toggle(self):
        with self._lock:
            self.active = self.REAR if self.active == self.FRONT else self.FRONT
            self._pre_reverse = self.active
        name = "REAR" if self.active == self.REAR else "FRONT"
        print(f"Camera switched to: {name}")

    def set_reverse(self, reversing):
        with self._lock:
            if reversing:
                self._pre_reverse = self.active   # remember current
                self.active      = self.REAR      # force rear
            else:
                self.active = self._pre_reverse   # restore previous

    def is_rear_active(self):
        return self.active == self.REAR

    # ── Frame reading ──────────────────────────────────────────────────────────
    def read(self):
        with self._lock:
            active = self.active

        cam_config = (
            self.config.front_parking_config if active == self.FRONT
            else self.config.rear_parking_config
        )

        cap = self._cameras.get(active)
        if cap and cap.isOpened():
            ret, frame = cap.read()
            if ret:
                frame = self._apply_flip(frame, cam_config)
                return True, frame, active, cam_config  # return parking config too

        return False, None, active, cam_config



    def release(self):
        for cap in self._cameras.values():
            cap.release()
        if self._gpio:
            self._gpio.cleanup()

    def _setup_front_button(self):
        try:
            import RPi.GPIO as GPIO
            pin = self.config.front_overlay_button_pin
            GPIO.setup(pin, GPIO.IN, pull_up_down=GPIO.PUD_UP)
            GPIO.add_event_detect(
                pin,
                GPIO.FALLING,
                callback=lambda ch: self._on_front_button(),
                bouncetime=300
            )
            print(f"✅ Front overlay button ready — GPIO{pin}")
            return GPIO
        except Exception as e:
            print(f"⚠️  Front button GPIO not available ({e})")
            return None

    def _on_front_button(self):
        # Called from GPIO interrupt — delegate to can_reader
        # CameraSwitcher doesn't own can_reader so we use a callback
        if self._front_button_callback:
            self._front_button_callback()