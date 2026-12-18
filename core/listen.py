"""Microphone, wake word and speech-to-text."""
import queue
import re
import select
import subprocess
import tempfile
import threading
import time
from pathlib import Path

import numpy as np
import sherpa_onnx
import speech_recognition as sr

from config import MODELS_DIR, WAKE_SCORE, WAKE_THRESHOLD

RATE = 16000                     # what the speech models expect
KWS = MODELS_DIR / "sherpa-onnx-kws-zipformer-gigaspeech-3.3M-2024-01-01"
PART = "epoch-12-avg-2-chunk-16-left-64"

# Different ways the model may hear "Hey R2-D2", split into its word pieces
KEYWORDS = """\
▁HE Y ▁ R ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁ARE ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁OUR ▁TWO ▁ D ▁TWO @R2D2
▁HE Y ▁ARE ▁TWO ▁DE ▁TWO @R2D2
▁HE Y ▁A R T O O ▁DE T O O @R2D2
▁ R ▁TWO ▁ D ▁TWO @R2D2
▁ARE ▁TWO ▁ D ▁TWO @R2D2
"""


def find_mic():
    """Returns (name, ALSA device, sample rate) of the first USB mic, or None."""
    for path in sorted(Path("/proc/asound").glob("card*/stream0")):
        try:
            text = path.read_text()
        except OSError:
            continue
        name, _, capture = text.partition("Capture:")
        if capture:
            rates = " ".join(re.findall(r"Rates: (.*)", capture))
            rate = 44100 if "44100" in rates or "continuous" in rates else 48000
            card = path.parent.name.removeprefix("card")
            return name.split(" at ")[0].strip(), f"plughw:{card},0", rate
    return None


class Mic(threading.Thread):
    """Reads the USB mic all the time and hands out 0.1 s pieces at 16 kHz.
    The recording runs in its own small program (arecord), so it can be
    restarted if the mic stops sending sound or is unplugged."""

    def __init__(self):
        super().__init__(daemon=True)
        self.pieces = queue.Queue(maxsize=50)
        self.running = True
        self.working = False
        self.recorder = None

    def run(self):
        problem = None
        while self.running:
            try:
                new_problem = self._record()
            except Exception as e:
                new_problem = f"{e!r}."
            self.working = False
            if self.running:
                if new_problem != problem:
                    print(f"Mic: {new_problem.rstrip('.')}. Trying again...")
                problem = new_problem
                time.sleep(1)

    def _record(self):
        """Records until something goes wrong, then says what."""
        mic = find_mic()
        if mic is None:
            return "no USB mic found."
        name, device, rate = mic
        self._prepare(rate)
        size = rate // 10 * 2                    # bytes in 0.1 seconds
        self.recorder = subprocess.Popen(
            ["arecord", "-q", "-D", device, "-f", "S16_LE", "-c", "1", "-r", str(rate),
             "-t", "raw", "--buffer-time=500000", "--period-time=50000"],
            stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0, start_new_session=True)
        pipe = self.recorder.stdout
        data = b""
        try:
            while self.running:
                if not select.select([pipe], [], [], 2)[0]:
                    return "stopped sending sound."
                new = pipe.read(size - len(data))
                if not new:
                    error = self.recorder.stderr.read().decode(errors="replace").strip()
                    return error.split("\n")[-1] or "the recording stopped."
                data += new
                if len(data) == size:
                    if not self.working:
                        print(f"Mic: {name} at {rate} Hz")
                        self.working = True
                    self._add(self._to_16k(data))
                    data = b""
        finally:
            self.recorder.kill()
            self.recorder.wait()
            pipe.close()
            self.recorder.stderr.close()

    def _prepare(self, rate):
        # Low-pass filter, so high sounds don't turn into noise at 16 kHz
        n = np.arange(-40, 41)
        cut = 2 * 7200 / rate
        self.fir = (cut * np.sinc(cut * n) * np.hamming(81)).astype(np.float32)
        self.tail = np.zeros(81, dtype=np.float32)
        self.where = np.arange(RATE // 10) * rate / RATE

    def _to_16k(self, raw):
        x = np.frombuffer(raw, dtype=np.int16).astype(np.float32) / 32768
        x = np.concatenate([self.tail, x])
        self.tail = x[-81:]
        smooth = np.convolve(x, self.fir, "valid")
        return np.interp(self.where, np.arange(len(smooth)), smooth).astype(np.float32)

    def _add(self, piece):
        if self.pieces.full():
            try:
                self.pieces.get_nowait()         # drop the oldest sound
            except queue.Empty:
                pass
        self.pieces.put(piece)

    def get(self):
        """Returns the next piece of sound, or silence if the mic isn't working."""
        try:
            return self.pieces.get(timeout=0.5)
        except queue.Empty:
            return np.zeros(RATE // 10, dtype=np.float32)

    def flush(self):
        while True:
            try:
                self.pieces.get_nowait()
            except queue.Empty:
                return

    def close(self):
        self.running = False
        self.join(timeout=3)


class WakeWord:
    def __init__(self):
        with tempfile.NamedTemporaryFile("w", suffix=".txt", encoding="utf-8") as f:
            f.write(KEYWORDS)
            f.flush()
            self.spotter = sherpa_onnx.KeywordSpotter(
                tokens=str(KWS / "tokens.txt"),
                encoder=str(KWS / f"encoder-{PART}.int8.onnx"),
                decoder=str(KWS / f"decoder-{PART}.onnx"),
                joiner=str(KWS / f"joiner-{PART}.int8.onnx"),
                keywords_file=f.name, num_threads=1,
                keywords_score=WAKE_SCORE, keywords_threshold=WAKE_THRESHOLD)
        self.reset()

    def reset(self):
        self.stream = self.spotter.create_stream()

    def heard(self, piece):
        self.stream.accept_waveform(RATE, piece)
        while self.spotter.is_ready(self.stream):
            self.spotter.decode_stream(self.stream)
            if self.spotter.get_result(self.stream):
                self.reset()
                return True
        return False


class Speech:
    """Finds where a sentence starts and stops, then turns it into text."""

    def __init__(self):
        cfg = sherpa_onnx.VadModelConfig()
        cfg.silero_vad.model = str(MODELS_DIR / "silero_vad.onnx")
        cfg.silero_vad.threshold = 0.5
        cfg.silero_vad.min_silence_duration = 0.7   # pause that ends a sentence
        cfg.silero_vad.min_speech_duration = 0.25
        cfg.silero_vad.max_speech_duration = 12
        cfg.sample_rate = RATE
        self.vad = sherpa_onnx.VoiceActivityDetector(cfg, buffer_size_in_seconds=30)
        self.google = sr.Recognizer()
        self.google.operation_timeout = 8

    def record(self, mic, timeout, cancelled, earlier=()):
        """Returns one spoken sentence, or None after silence or a cancel.
        earlier = sound from just before this call."""
        self.vad.reset()
        while not self.vad.empty():
            self.vad.pop()
        waiting = list(earlier)
        sound = []
        talking = False
        deadline = time.monotonic() + timeout
        while not cancelled():
            piece = waiting.pop(0) if waiting else mic.get()
            sound.append(piece)
            self.vad.accept_waveform(piece)
            if not self.vad.empty():
                return np.concatenate(sound)
            if self.vad.is_speech_detected():
                talking = True
                deadline = time.monotonic() + timeout
            else:
                if not talking:
                    sound = sound[-6:]       # keep 0.6 s, so the start isn't cut off
                if time.monotonic() > deadline:
                    return None
        return None

    def to_text(self, samples):
        """Returns "" if the words weren't understood."""
        loud = samples / max(float(np.abs(samples).max()), 0.01) * 0.8
        data = (loud * 32767).astype(np.int16).tobytes()
        try:
            return self.google.recognize_google(sr.AudioData(data, RATE, 2)).lower()
        except sr.UnknownValueError:
            return ""
