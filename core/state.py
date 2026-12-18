"""What the robot is doing right now. Shared by the LED, OLED and dashboard."""
import threading
import time
from datetime import datetime


class State:
    def __init__(self):
        self._lock = threading.Lock()
        self.status = "starting"
        self.text = "Waking up..."
        self.history = []
        self.last_chat = 0.0

    def set(self, status, text=""):
        with self._lock:
            self.status, self.text = status, text

    def screen(self):
        with self._lock:
            return self.status, self.text

    def add_chat(self, question, answer):
        now = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self.history += [
                {"role": "user", "message": question, "time": now},
                {"role": "assistant", "message": answer, "time": now},
            ]
            self.history = self.history[-20:]
            self.last_chat = time.monotonic()

    def get_chat(self):
        with self._lock:
            return list(self.history)

    def clear_chat(self):
        with self._lock:
            self.history = []

    def for_dashboard(self):
        chat = self.get_chat()
        last = {m["role"]: m["message"] for m in chat}
        return {
            "status": self.status,
            "last_command": last.get("user", ""),
            "last_response": last.get("assistant", ""),
            "conversation_history": chat,
        }
