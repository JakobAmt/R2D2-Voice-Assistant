"""Starts the whole robot: LED, OLED, button, dashboard and voice."""
import os
os.environ.setdefault("GPIOZERO_PIN_FACTORY", "lgpio")

import queue
import signal
import sys
import threading
import time
import traceback
from collections import deque
from concurrent.futures import ThreadPoolExecutor

from gpiozero import Button

from config import (BUTTON_PIN, CHAT_MEMORY, MAX_NOT_UNDERSTOOD, SILENCE_TIMEOUT,
                    SPEAKER_ENABLED)
from core import brain, commands
from core.listen import Mic, Speech, WakeWord
from core.settings import Settings
from core.state import State
from hardware.led import Led
from hardware.oled import Oled, make_pages
from skills import timer
from web import server


def explain(error):
    """Turns an error into something useful for the small screen."""
    code = getattr(error, "code", None)          # set by Gemini errors
    if code == 402:
        return "My Gemini credits are empty. I can still do time, weather and timers."
    if code == 429:
        return "Too many questions for Gemini. Try again in a minute."
    if code in (401, 403):
        return "Gemini refused my API key."
    if code:
        return f"Gemini has a problem (error {code})."
    return "I can't get online. Check the internet."


class Robot:
    def __init__(self):
        self.state = State()
        self.settings = Settings()
        self.led = Led(self.state, self.settings)
        self.oled = Oled(self.state)
        self.led.start()
        self.oled.start()
        self.pressed = threading.Event()
        self.button = Button(BUTTON_PIN, pull_up=True, bounce_time=0.05)
        self.button.when_pressed = self.pressed.set
        self.worker = ThreadPoolExecutor(max_workers=4)
        self.typed = queue.Queue(maxsize=5)      # messages from the dashboard
        self.mic = None

    def start(self):
        self.wake_word = WakeWord()
        self.speech = Speech()
        self.mic = Mic()
        self.mic.start()
        server.start(self)

    # --- Small helpers ---
    def button_pressed(self):
        if self.pressed.is_set():
            self.pressed.clear()
            return True
        return False

    def next_typed(self):
        try:
            return self.typed.get_nowait()
        except queue.Empty:
            return None

    def wait(self, seconds, typing_stops=False):
        """Waits, but returns True straight away if the button is pressed."""
        end = time.monotonic() + seconds
        while time.monotonic() < end:
            if self.button_pressed() or typing_stops and not self.typed.empty():
                return True
            time.sleep(0.02)
        return False

    def background(self, job, *args):
        """Runs a slow job. Returns None if the button cancels it."""
        future = self.worker.submit(job, *args)
        while not future.done():
            if self.wait(0.05):
                return None
        return future.result()

    def show(self, status, text):
        """Shows text page by page. The button or a new message skips the rest."""
        for page in make_pages(text):
            self.state.set(status, page)
            if self.wait(max(2.5, len(page) * 0.07), typing_stops=True):
                return

    def check_timers(self):
        name = timer.finished()
        if name:
            print(f"Timer finished: {name}")
            self.state.set("alarm", f"Timer done!\n{name}\nSay Hey R2-D2\nto stop")
            self.mic.flush()
            self.wake_word.reset()
            end = time.monotonic() + 20
            while time.monotonic() < end and not self.button_pressed() and self.typed.empty():
                if self.wake_word.heard(self.mic.get()):
                    break
            self.mic.flush()
            self.wake_word.reset()
            return True
        return False

    # --- Idle: wait for the wake word or the button ---
    def idle(self):
        self.state.set("standby")
        self.wake_word.reset()
        self.mic.flush()
        self.pressed.clear()
        recent = deque(maxlen=3)                 # the last 0.3 s of sound
        while True:
            if self.check_timers():
                self.state.set("standby")
            if self.state.history and time.monotonic() - self.state.last_chat > CHAT_MEMORY:
                self.state.clear_chat()
            text = self.next_typed()
            if text:
                print(f"Typed: {text}")
                self.respond(text)
                self.state.set("standby")
                self.wake_word.reset()
                self.mic.flush()
            if self.button_pressed():
                return ()
            recent.append(self.mic.get())
            if self.wake_word.heard(recent[-1]):
                return tuple(recent)

    # --- One question and its answer ---
    def think(self, text):
        answer = commands.handle(text)
        return answer if answer is not None else brain.ask(text, self.state.get_chat())

    def respond(self, text):
        """Answers one question. Returns False when the chat is over."""
        self.state.set("processing")
        if commands.is_goodbye(text):
            self.show("speaking", "Always! I'm here to help.")
            self.state.clear_chat()
            return False
        self.state.ask(text)
        try:
            reply = self.background(self.think, text)
        except Exception as e:
            print(f"Error: {e!r}")
            self.state.add_chat(text, explain(e), failed=True)
            self.show("error", explain(e))
            return False
        if reply is None:                        # cancelled with the button
            self.state.ask(None)
            return False
        self.answer(text, reply)
        return True

    def answer(self, question, reply):
        print(f"Robot: {reply}")
        self.state.add_chat(question, reply)
        voice = None
        if SPEAKER_ENABLED:
            from hardware.audio import speak_text
            voice = self.worker.submit(speak_text, reply)
        self.show("speaking", reply)
        if voice:
            voice.result()

    def conversation(self, earlier):
        misses = 0
        hint = ""
        while True:
            self.state.set("listening", hint)
            samples = self.speech.record(
                self.mic, SILENCE_TIMEOUT,
                lambda: self.button_pressed() or timer.due() or not self.typed.empty(), earlier)
            earlier = ()

            text = self.next_typed()
            if text:
                print(f"Typed: {text}")
            elif samples is None:
                return                           # silence, button or timer: back to idle
            else:
                self.state.set("processing")
                text = self.background(self.speech.to_text, samples)
                if text is None:
                    return
                print(f"You: {text or '(not understood)'}")
                if not text:
                    misses += 1
                    if misses >= MAX_NOT_UNDERSTOOD:
                        return
                    hint = "Say that again?"
                    self.mic.flush()
                    continue

            misses, hint = 0, ""
            if not self.respond(text):
                return
            self.mic.flush()                     # ignore sound from while it answered

    def run(self):
        self.start()
        print('Ready. Say "Hey R2-D2" or press the button.')
        while True:
            earlier = self.idle()
            print("Listening...")
            try:
                self.conversation(earlier)
            except Exception as e:
                print(f"Error: {e!r}")
                self.show("error", explain(e))

    def close(self):
        if self.mic:
            self.mic.close()
        self.oled.close()
        self.led.close()
        self.button.close()


def stop(*_):
    raise KeyboardInterrupt


if __name__ == "__main__":
    signal.signal(signal.SIGTERM, stop)
    robot, code = None, 0
    try:
        robot = Robot()
        robot.run()
    except KeyboardInterrupt:
        print("\nShutting down.")
    except Exception:
        traceback.print_exc()
        code = 1
    if robot:
        robot.close()
    sys.stdout.flush()
    os._exit(code)                               # don't wait for a slow web request
