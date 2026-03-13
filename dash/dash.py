from dash.camera_switcher import CameraSwitcher
from parking.camera       import ParkingCamera
from parking.can.can_reader import CANReader
import cv2


class Dash:

    def __init__(self, config):
        self.dash_config = config.dash_config
        self.config = self.dash_config.front_parking_config

        self.switcher = CameraSwitcher(self.dash_config)

        # 2 can readers
        self.can_reader_front = CANReader(self.dash_config.front_parking_config.can)
        self.can_reader_rear = CANReader(self.dash_config.rear_parking_config.can)
        # Can reader that is currently active ! ! ! ! !
        self.can_reader = self.can_reader_front

        # Should show the parking sensors
        self.show_parking_sensors = False

        self.toggled_camera = None

        self._prev_reverse = False

        # One compositor per camera — each has its own config
        self.front_compositor = ParkingCamera(self.dash_config.front_parking_config)
        self.rear_compositor = ParkingCamera(self.dash_config.rear_parking_config)

        self.switcher.set_front_button_callback(True)

    def _active_compositor(self, active):
        return self.rear_compositor if active == CameraSwitcher.REAR \
               else self.front_compositor

    def _active_can_reader(self, active):
        reversing = self.can_reader.is_reversing()
        if (reversing):
            self.can_reader = self.can_reader_rear
        elif self.toggled_camera == CameraSwitcher.FRONT: self.can_reader = self.can_reader_front
        elif self.toggled_camera == CameraSwitcher.REAR: self.can_reader = self.can_reader_rear
        else: self.can_reader = self.can_reader_front

    def _active_config_parking(self, active):
        reversing = self.can_reader.is_reversing()
        if (reversing):
            self.parking_config = self.dash_config.rear_parking_config
        elif self.toggled_camera == CameraSwitcher.FRONT: self.parking_config = self.dash_config.front_parking_config
        elif self.toggled_camera == CameraSwitcher.REAR: self.parking_config = self.dash_config.rear_parking_config
        else: self.parking_config = self.dash_config.front_parking_config

    def _sensors(self):
        reversing = self.can_reader.is_reversing()
        if (reversing):
            self.show_parking_sensors = True
        elif (self.switcher.active == CameraSwitcher.REAR):
            self.show_parking_sensors = False
        else:
            self.show_parking_sensors = self.can_reader.should_show_front_overlay()

    def run(self):
        cv2.namedWindow("Dash", cv2.WINDOW_NORMAL)
        if self.dash_config.fullscreen:
            cv2.setWindowProperty("Dash", cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN)

        self.can_reader.start()
        self.front_compositor.beeper.start()
        self.rear_compositor.beeper.start()

        print("Dash running — C to switch camera, R to simulate reverse, T to simulate timeout, Q to quit")

        while True:
            active = self.switcher.active
            # Change to correct can reader, if reversing, else stay on this one
            self._active_can_reader(active)
            self._active_config_parking(active)
            self._sensors()

            reversing  = self.can_reader.is_reversing()

            if reversing != self._prev_reverse:
                self.switcher.set_reverse(reversing)
                self._prev_reverse = reversing

            ret, frame, active, parking_config = self.switcher.read()
            compositor = self._active_compositor(active)

            if not ret:
                frame = compositor._no_camera_frame()

            show_overlay = self.show_parking_sensors

            distances = self.can_reader.get_distances()
            active_d  = [d for d in distances if d < 999]

            if show_overlay:
                compositor.beeper.update(min(active_d) if active_d else 999)
                compositor.draw_overlay(frame, distances)
            else:
                compositor.beeper.update(999)

            if self.can_reader.is_timed_out():
                compositor._draw_can_timeout_warning(frame)

            self._draw_label(frame, active)

            cv2.imshow("Dash", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):   break
            elif key == ord("c"): self.switcher.toggle()
            elif key == ord("o"):
                if (self.switcher.active == CameraSwitcher.REAR):
                    self.can_reader = self.can_reader_rear
                    self.switcher.set_reverse(False)
                else:
                    self.can_reader = self.can_reader_rear
                    self.switcher.set_reverse(True)
                    self.can_reader.simulate_reverse()
            elif key == ord("t"): self.can_reader.simulate_timeout()
            elif key == ord("f"): self.can_reader.simulate_overlay()

        self._cleanup()
    def _draw_label(self, frame, active):
        if active == CameraSwitcher.REAR and self.show_parking_sensors:
            label, colour = "REAR — SENSORS ACTIVE",       (0, 140, 255)
        elif active == CameraSwitcher.FRONT and self.show_parking_sensors:
            label, colour = "FRONT — SENSORS ACTIVE", (0, 220, 220)
        elif active == CameraSwitcher.REAR:
            label, colour = "REAR",                    (0, 220, 80)
        else:
            label, colour = "FRONT",                   (0, 220, 80)

        cv2.putText(frame, label, (11, 31), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (0, 0, 0), 3)
        cv2.putText(frame, label, (10, 30), cv2.FONT_HERSHEY_SIMPLEX, 0.7, colour,    2)

    def _cleanup(self):
        self.front_compositor.beeper.stop()
        self.rear_compositor.beeper.stop()
        self.can_reader_front.stop()
        self.can_reader_rear.stop()
        self.switcher.release()
        cv2.destroyAllWindows()