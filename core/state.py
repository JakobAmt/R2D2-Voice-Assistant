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
        self.question = None
        self.last_chat = 0.0

    def set(self, status, text=""):
        with self._lock:
            self.status, self.text = status, text

    def screen(self):
        with self._lock:
            return self.status, self.text

    def ask(self, question):
        """Shows the question on the dashboard while the robot thinks."""
        with self._lock:
            self.question = question

    def add_chat(self, question, answer, failed=False):
        now = datetime.now().strftime("%H:%M:%S")
        with self._lock:
            self.history += [
                {"role": "user", "message": question, "time": now, "failed": failed},
                {"role": "error" if failed else "assistant", "message": answer,
                 "time": now, "failed": failed},
            ]
            self.history = self.history[-20:]
            self.question = None
            self.last_chat = time.monotonic()

    def get_chat(self):
        """The chat for Gemini, without questions that failed."""
        with self._lock:
            return [m for m in self.history if not m["failed"]]

    def clear_chat(self):
        with self._lock:
            self.history = []
            self.question = None

    def for_dashboard(self):
        with self._lock:
            chat = list(self.history)
            if self.question:
                chat.append({"role": "user", "message": self.question, "time": "..."})
        last = {m["role"]: m["message"] for m in chat}
        return {
            "status": self.status,
            "last_command": last.get("user", ""),
            "last_response": last.get("assistant", ""),
            "conversation_history": chat,
        }
