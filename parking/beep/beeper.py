import threading
import time

import platform
import os

if platform.system() == "Windows":
    import winsound
else:
    import numpy as np
    import sounddevice as sd

class Beeper:

    def __init__(self, config):
        self.config       = config
        self._current_dist = 999
        self._running     = False
        self._thread      = None

    def start(self):
        self._running = True
        self._thread  = threading.Thread(target=self._loop, daemon=True)
        self._thread.start()

    def stop(self):
        self._running = False

    def update(self, dist):
        self._current_dist = dist

    def _loop(self):
        while self._running:
            dist = self._current_dist

            if dist >= 999 or dist > self.config.start_distance_cm:
                time.sleep(0.3)
                continue

            self._beep()

            if dist < self.config.critical_distance_cm:
                gap = 0.0
            elif dist < 50:
                gap = 0.1
            elif dist < 100:
                gap = 0.3
            else:
                gap = 0.6

            time.sleep(gap)

    def _beep(self):
        if self.config.disabled:
            return

        # Use custom sound file if specified
        if self.config.sound_file and os.path.exists(self.config.sound_file):
            if platform.system() == "Windows":
                winsound.PlaySound(self.config.sound_file, winsound.SND_FILENAME)
            else:
                import sounddevice as sd
                import soundfile as sf
                data, samplerate = sf.read(self.config.sound_file)
                sd.play(data, samplerate)
                sd.wait()
            return

        # Fall back to generated tone
        if platform.system() == "Windows":
            winsound.Beep(self.config.frequency, self.config.duration)
        else:
            import numpy as np
            import sounddevice as sd
            duration = self.config.duration / 1000
            t = np.linspace(0, duration, int(44100 * duration))
            wave = 0.4 * np.sin(2 * np.pi * self.config.frequency * t).astype(np.float32)
            sd.play(wave, 44100)
            sd.wait()