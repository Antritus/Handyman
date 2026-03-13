import threading
import time


class GPIOSensorReader:

    def __init__(self, config):
        self.config     = config
        self._running   = False
        self._thread    = None
        self._lock      = threading.Lock()
        self._distances = [999, 999, 999, 999]
        self._smoothed  = [999, 999, 999, 999]
        self._gpio      = self._setup_gpio()

    def _setup_gpio(self):
        try:
            import RPi.GPIO as GPIO
            GPIO.setmode(GPIO.BCM)
            for trig, echo in self.config.gpio_sensor_pins:
                GPIO.setup(trig, GPIO.OUT)
                GPIO.setup(echo, GPIO.IN)
                GPIO.output(trig, False)
            print(f"✅ GPIO sensors ready — {len(self.config.gpio_sensor_pins)} sensors")
            return GPIO
        except Exception as e:
            print(f"⚠️  GPIO not available ({e}) — sensor simulation active")
            return None

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._gpio:
            self._gpio.cleanup()

    def get_distances(self):
        with self._lock:
            return list(self._smoothed)

    def _loop(self):
        if self._gpio:
            self._loop_real()
        else:
            self._loop_simulation()

    # ── Real GPIO ──────────────────────────────────────────────────────────────
    def _loop_real(self):
        while self._running:
            raw = []
            for trig, echo in self.config.gpio_sensor_pins:
                dist = self._measure(trig, echo)
                raw.append(dist)

            with self._lock:
                self._distances = raw
                self._apply_smoothing(raw)

            time.sleep(0.05)   # ~20Hz

    def _measure(self, trig, echo):
        GPIO = self._gpio

        # Send 10us trigger pulse
        GPIO.output(trig, True)
        time.sleep(0.00001)
        GPIO.output(trig, False)

        # Wait for echo to go high
        timeout_start = time.time()
        while GPIO.input(echo) == 0:
            if time.time() - timeout_start > self.config.gpio_timeout_seconds:
                return 999   # no echo — nothing detected

        pulse_start = time.time()

        # Wait for echo to go low
        while GPIO.input(echo) == 1:
            if time.time() - pulse_start > self.config.gpio_timeout_seconds:
                return 999

        pulse_end = time.time()

        # Distance = (time * speed of sound) / 2
        duration = pulse_end - pulse_start
        distance = int((duration * 34300) / 2)   # result in cm

        if distance > self.config.gpio_max_distance_cm:
            return 999

        return distance

    # ── Smoothing ──────────────────────────────────────────────────────────────
    def _apply_smoothing(self, new_distances):
        alpha  = 1.0 - self.config.smoothing
        result = []
        for new, old in zip(new_distances, self._smoothed):
            if new == 999 or old == 999:
                result.append(new)
            else:
                result.append(int(old + alpha * (new - old)))
        self._smoothed = result

    # ── Simulation ─────────────────────────────────────────────────────────────
    def _loop_simulation(self):
        import math
        import random
        t = 0
        while self._running:
            t += 0.05
            base = 150 - (t * 5) % 160
            raw  = [
                max(10, int(base + math.sin(t + i) * 20 + random.randint(-15, 15)))
                for i in range(4)
            ]
            with self._lock:
                self._distances = raw
                self._apply_smoothing(raw)
            time.sleep(0.05)