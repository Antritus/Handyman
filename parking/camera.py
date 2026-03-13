import cv2
from parking.beep.beeper    import Beeper
from parking.can.can_reader import CANReader
from parking.parking_config         import ParkingConfig
from parking.sensor.gpio_sensor_reader import GPIOSensorReader


class ParkingCamera:

    def __init__(self, config: ParkingConfig):
        self.config  = config
        self.mouse_x = 0
        self.mouse_y = 0
        self.beeper  = Beeper(config.beep)
        self.reader  = self._create_reader()

    def _create_reader(self):
        source = self.config.sensor.source
        if source == "can":
            print("Sensor source: CAN bus")
            return CANReader(self.config.can)
        elif source == "gpio":
            print("Sensor source: GPIO sensors")
            return GPIOSensorReader(self.config.sensor)
        else:
            print("Sensor source: simulation")
            return CANReader(self.config.can)

    # ── Mouse ──────────────────────────────────────────────────────────────────
    def _on_mouse(self, event, x, y, flags, param):
        self.mouse_x = x
        self.mouse_y = y

    # ── Layout ─────────────────────────────────────────────────────────────────
    def _get_van_bounds(self, frame):
        h, w = frame.shape[:2]
        return {
            "van_left":  int(w * 0.30),
            "van_right": int(w * 0.70),
            "bumper_y":  int(h * 0.95),
            "vp_left":   int(w * 0.35),
            "vp_right":  int(w * 0.65),
            "vp_y":      int(h * 0.40),
        }

    def _get_sensor_positions(self, frame):
        b = self._get_van_bounds(frame)
        spacing = (b["van_right"] - b["van_left"]) // 3
        y = b["bumper_y"]
        return [
            (b["van_left"],             y),
            (b["van_left"] + spacing,   y),
            (b["van_left"] + spacing*2, y),
            (b["van_right"],            y),
        ]

    # ── Colour ─────────────────────────────────────────────────────────────────
    def _get_colour(self, dist_cm):
        if dist_cm < 30:  return (0, 0,   220)
        if dist_cm < 50:  return (0, 100, 255)
        if dist_cm < 100: return (0, 220, 220)
        return (0, 220, 80)

    # ── Simulation ─────────────────────────────────────────────────────────────
    def _mouse_to_distances(self, frame):
        dist   = int((1 - self.mouse_y / frame.shape[0]) * 200)
        dist   = max(10, min(200, dist))
        zone_w = frame.shape[1] / 4
        distances = []
        for i in range(4):
            sensor_cx = (i + 0.5) * zone_w
            proximity = 1 - abs(self.mouse_x - sensor_cx) / (zone_w * 2)
            proximity = max(0, proximity)
            distances.append(999 if proximity < 0.3 else dist)
        return distances

    # ── Draw ───────────────────────────────────────────────────────────────────
    def _draw_guide_lines(self, frame):
        b = self._get_van_bounds(frame)
        zones = [
            (0.90, (0, 0,   220), "0.3m"),
            (0.78, (0, 140, 255), "0.5m"),
            (0.65, (0, 220, 220), "1.0m"),
            (0.52, (0, 220, 80),  "1.5m"),
        ]
        cv2.line(frame, (b["van_left"],  b["bumper_y"]), (b["vp_left"],  b["vp_y"]), (180, 180, 180), 3)
        cv2.line(frame, (b["van_right"], b["bumper_y"]), (b["vp_right"], b["vp_y"]), (180, 180, 180), 3)
        h = frame.shape[0]
        for y_pct, colour, label in zones:
            y = int(h * y_pct)
            t = (y - b["bumper_y"]) / (b["vp_y"] - b["bumper_y"])
            x_left  = int(b["van_left"]  + t * (b["vp_left"]  - b["van_left"]))
            x_right = int(b["van_right"] + t * (b["vp_right"] - b["van_right"]))
            cv2.line(frame, (x_left, y), (x_right, y), colour, 3)
            cv2.putText(frame, label, (x_right + 8, y + 5),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.45, colour, 1)

    def _draw_sensor_lines(self, frame, distances):
        b         = self._get_van_bounds(frame)
        positions = self._get_sensor_positions(frame)
        for (x, bumper_y), dist in zip(positions, distances):
            if dist == 999:
                continue
            colour = self._get_colour(dist)
            t      = max(0, min(200, dist)) / 200.0
            line_y = int(bumper_y + t * (b["vp_y"] - bumper_y))
            cv2.line(frame, (x, bumper_y), (x, line_y), colour, 2)

    def _draw_sensors(self, frame, distances):
        positions = self._get_sensor_positions(frame)
        for (x, y), dist in zip(positions, distances):
            if dist == 999:
                cv2.circle(frame, (x, y), 12, (80, 80, 80), -1)
                continue
            colour = self._get_colour(dist)
            cv2.circle(frame, (x, y), 12, colour, -1)
            cv2.putText(frame, f"{dist}cm", (x - 20, y - 20),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 2)

    def _draw_critical_border(self, frame, distances):
        active = [d for d in distances if d < 999]
        if not active:
            return
        if min(active) < self.config.critical_distance_cm:
            h, w = frame.shape[:2]
            cv2.rectangle(frame, (0, 0), (w, h), (0, 0, 220), 8)

    def _draw_bottom_strip(self, frame, distances):
        h, w    = frame.shape[:2]
        strip_y = h - 50
        bar_w   = w // 4
        overlay = frame.copy()
        cv2.rectangle(overlay, (0, strip_y), (w, h), (0, 0, 0), -1)
        cv2.addWeighted(overlay, 0.6, frame, 0.4, 0, frame)
        for i, (dist, label) in enumerate(zip(distances, ["L", "CL", "CR", "R"])):
            x      = i * bar_w
            colour = self._get_colour(dist) if dist < 999 else (80, 80, 80)
            cv2.putText(frame, label, (x + 10, strip_y + 18),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, (180, 180, 180), 1)
            if dist < 999:
                fill = int((bar_w - 60) * max(0, 1 - dist / 200))
                cv2.rectangle(frame, (x + 35, strip_y + 6),
                              (x + 35 + fill, strip_y + 28), colour, -1)
            txt = f"{dist}cm" if dist < 999 else "---"
            cv2.putText(frame, txt, (x + bar_w - 70, strip_y + 38),
                        cv2.FONT_HERSHEY_SIMPLEX, 0.5, colour, 1)
            if i < 3:
                cv2.line(frame, (x + bar_w, strip_y), (x + bar_w, h), (50, 50, 50), 1)

    def _draw_closest(self, frame, distances):
        active = [d for d in distances if d < 999]
        if not active:
            return
        closest = min(active)
        colour  = self._get_colour(closest)
        cv2.putText(frame, f"{closest}cm", (frame.shape[1] - 160, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.8, (0, 0, 0), 6)
        cv2.putText(frame, f"{closest}cm", (frame.shape[1] - 160, 60),
                    cv2.FONT_HERSHEY_SIMPLEX, 1.8, colour, 3)

    def  _draw_can_timeout_warning(self, frame):
        h, w = frame.shape[:2]
        text = "PDC SIGNAL LOST"
        font = cv2.FONT_HERSHEY_SIMPLEX
        size = cv2.getTextSize(text, font, 1.0, 2)[0]
        x    = (w - size[0]) // 2
        cv2.putText(frame, text, (x + 1, 41), font, 1.0, (0, 0, 0),   3)
        cv2.putText(frame, text, (x,     40), font, 1.0, (0, 0, 220), 2)

    def _no_camera_frame(self):
        import numpy as np
        h, w  = 720, 1280
        frame = np.zeros((h, w, 3), dtype=np.uint8)
        frame[:] = (0, 0, 40)
        text      = "NO CAMERA SIGNAL"
        font      = cv2.FONT_HERSHEY_SIMPLEX
        scale     = 1.5
        thickness = 3
        size      = cv2.getTextSize(text, font, scale, thickness)[0]
        x         = (w - size[0]) // 2
        y         = (h - size[1]) // 2
        cv2.putText(frame, text, (x + 2, y + 2), font, scale, (0, 0, 0),   thickness + 2)
        cv2.putText(frame, text, (x,     y),      font, scale, (0, 0, 220), thickness)
        cv2.rectangle(frame, (4, 4), (w - 4, h - 4), (0, 0, 180), 4)
        return frame

    # ── Overlay — called by Dash, not run() ────────────────────────────────────
    def draw_overlay(self, frame, distances):
        overlay = frame.copy()

        if self.config.draw_guide_lines:  self._draw_guide_lines(overlay)
        if self.config.draw_sensor_lines: self._draw_sensor_lines(overlay, distances)
        if self.config.draw_sensors:      self._draw_sensors(overlay, distances)

        cv2.addWeighted(overlay, self.config.overlay_opacity,
                        frame,   1 - self.config.overlay_opacity,
                        0, frame)

        if self.config.red_border_alert:
            self._draw_critical_border(frame, distances)

        if self.config.debug:
            self._draw_bottom_strip(frame, distances)
            self._draw_closest(frame, distances)

        if self.reader.is_timed_out():
            self._draw_can_timeout_warning(frame)

    # ── Standalone run — only used when running parking alone without Dash ─────
    def run(self):
        import cv2
        cap = cv2.VideoCapture(
            self.config.camera.index,
            self.config.camera.backend
        )

        if not cap.isOpened():
            raise RuntimeError("Cannot open camera")

        cv2.namedWindow("Parking", cv2.WINDOW_NORMAL)
        if self.config.fullscreen:
            cv2.setWindowProperty("Parking", cv2.WND_PROP_FULLSCREEN,
                                  cv2.WINDOW_FULLSCREEN)
        cv2.setMouseCallback("Parking", self._on_mouse)

        self.beeper.start()
        self.reader.start()

        while True:
            ret, frame = cap.read()

            if not ret:
                frame = self._no_camera_frame()

            reversing = self.reader.is_reversing()
            distances = self._mouse_to_distances(frame) if self.config.use_mouse_simulation \
                        else self.reader.get_distances()

            active = [d for d in distances if d < 999]
            self.beeper.update(min(active) if active and reversing else 999)

            if ret and reversing:
                self.draw_overlay(frame, distances, reversing)

            cv2.imshow("Parking", frame)

            key = cv2.waitKey(1) & 0xFF
            if key == ord("q"):
                break
            elif key == ord("t"):
                self.reader.simulate_timeout()
            elif key == ord("r"):
                self.reader.simulate_reverse()

        self.beeper.stop()
        self.reader.stop()
        cap.release()
        cv2.destroyAllWindows()