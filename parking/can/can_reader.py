import threading
import time

CAN_GEAR_ID = 0x540    # VW T5.1 Reverse gear
CAN_SPEED_ID = 0x320   # VW T5.1 speed

class CANReader:

    def __init__(self, config):
        self.config    = config
        self._running  = False
        self._thread   = None
        self._lock     = threading.Lock()
        # Timeout system
        self._last_received = None
        self._simulate_timeout = False
        # Reverse gear
        self._reverse = False
        self._simulate_reverse = False

        # front camera parking toggle stuff
        self._speed_kmh = 0
        self._simulate_speed_kmh = 0

        # How smooth should it be
        self._smoothed = [999, 999, 999, 999]
        # Latest PDC distances — 999 = no obstacle
        self._distances = [999, 999, 999, 999]

        # Try to connect to real CAN hardware
        self._bus = self._connect()

    def _connect(self):
        try:
            import can
            bus = can.interface.Bus(
                interface = self.config.interface,   # "socketcan" on Pi
                channel   = self.config.channel,     # "can0" on Pi
                bitrate   = self.config.bitrate,     # 500000
            )
            print(f"✅ CAN bus connected — {self.config.channel}")
            return bus
        except Exception as e:
            print(f"⚠️  CAN not available ({e}) — running in simulation mode")
            return None

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False
        if self._bus:
            self._bus.shutdown()

    def get_distances(self):
        with self._lock:
            return list(self._smoothed)

    def _loop(self):
        if self._bus:
            self._loop_real()
        else:
            self._loop_simulation()

    def should_show_front_overlay(self):
        if self._simulate_speed_kmh < self.config.overlay_speed_kmh:
            return True
        if self._bus is None:
            return False  # simulation — use key press only
        return self._speed_kmh < self.config.overlay_speed_kmh

    def should_show_overlay(self):
        if (self.should_show_front_overlay()):
            return True
        elif (self._reverse):
            return True
        return False

    # ── Real CAN ───────────────────────────────────────────────────────────────
    def _get_pdc_ids(self):
        ids = []
        if self.config.pdc_sensors in ("rear", "both"):
            ids.append(0x369)
        if self.config.pdc_sensors in ("front", "both"):
            ids.append(0x368)
        return ids

    def _loop_real(self):
        pdc_ids = self._get_pdc_ids()

        while self._running:
            try:
                msg = self._bus.recv(timeout=1.0)
                if not msg:
                    continue
                if msg.arbitration_id in pdc_ids:
                    self._decode_pdc(msg.data)
                elif msg.arbitration_id == CAN_GEAR_ID:
                    self._decode_gear(msg.data)
                elif msg.arbitration_id == CAN_SPEED_ID:
                    self._decode_speed(msg.data)
            except Exception as e:
                print(f"CAN read error: {e}")
                time.sleep(0.5)

    def _decode_gear(self, data):
        if len(data) >= 1:
            gear_raw = data[0] & 0x0F
            with self._lock:
                self._reverse = (gear_raw == 1)  # 1 = reverse on T5.1

    def _decode_speed(self, data):
        if len(data) >= 2:
            # T5.1 speed: bytes 1+2, big endian, factor 0.01 km/h
            raw = (data[0] << 8) | data[1]
            with self._lock:
                self._speed_kmh = raw * 0.01

    def _apply_smoothing(self, new_distances):
        alpha = 1.0 - self.config.smoothing  # how much new reading influences result
        result = []
        for new, old in zip(new_distances, self._smoothed):
            if new == 999 or old == 999:
                result.append(new)  # don't smooth appearing/disappearing obstacles
            else:
                result.append(int(old + alpha * (new - old)))
        self._smoothed = result

    def _decode_pdc(self, data):
        if len(data) >= 4:
            raw = [999 if data[i] == 0xFF else int(data[i]) for i in range(4)]
            with self._lock:
                self._distances = raw
                self._last_received = time.time()  # add this
                self._apply_smoothing(raw)

    def is_timed_out(self):
        if self._simulate_timeout:
            return True
        if self._bus is None:
            return False  # real simulation never times out
        if self._last_received is None:
            return True  # real CAN — never received anything
        return time.time() - self._last_received > self.config.timeout_seconds

    def is_reversing(self):
        if self._simulate_reverse:
            return True
        if self._bus is None:
            return self.config.reverse_on_startup
        return self._reverse

    # ── Simulation ─────────────────────────────────────────────────────────────
    def _loop_simulation(self):
        import math
        import random
        t = 0
        while self._running:
            t += 0.05
            base = 150 - (t * 5) % 160

            # Add random jitter to simulate noisy CAN readings
            raw = [
                max(10, int(base + math.sin(t + i) * 20 + random.randint(-15, 15)))
                for i in range(4)
            ]

            with self._lock:
                self._distances = raw
                self._apply_smoothing(raw)

            time.sleep(0.05)

    def simulate_timeout(self):
        self._simulate_timeout = not self._simulate_timeout
        state = "ON" if self._simulate_timeout else "OFF"
        print(f"Simulated timeout: {state}")

    def simulate_reverse(self):
        self._simulate_reverse = not self._simulate_reverse
        state = "ON" if self._simulate_reverse else "OFF"
        print(f"Simulated reverse: {state}")

    def simulate_overlay(self):
        self._simulate_speed_kmh = self.config.overlay_speed_kmh if self._simulate_speed_kmh == 0 else 0
        state = "ON" if self._simulate_speed_kmh > 0 else "OFF"
        print(f"Simulated overlay: {state}")
