import time
from datetime import datetime

WORDS = {"a": 1, "an": 1, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5,
         "ten": 10, "fifteen": 15, "twenty": 20, "thirty": 30}
SECONDS = {"second": 1, "minute": 60, "hour": 3600}
timers = []                      # list of (end time, name)


# --- Clock ---
def get_time():
    return f"It's {datetime.now():%H:%M}."

def get_date():
    now = datetime.now()
    return f"Today is {now:%A}, {now:%B} {now.day}."

def get_time_raw():
    return datetime.now().strftime("%H:%M")

def get_date_raw():
    return datetime.now().strftime("%A, %B %d")


# --- Timers ---
def set_timer(number, unit):
    amount = WORDS.get(number) or int(number)
    name = f"{amount} {unit}{'' if amount == 1 else 's'}"
    timers.append((time.monotonic() + amount * SECONDS[unit], name))
    return f"Timer set for {name}."

def cancel():
    if not timers:
        return "No timers are running."
    timers.clear()
    return "Timers cancelled."

def time_left():
    if not timers:
        return "No timers are running."
    minutes, seconds = divmod(int(min(timers)[0] - time.monotonic()), 60)
    return f"{minutes} min {seconds} sec left."

def due():
    return any(time.monotonic() >= end for end, _ in timers)

def finished():
    """Returns the name of a timer that just ended, or None."""
    for item in timers:
        if time.monotonic() >= item[0]:
            timers.remove(item)
            return item[1]
    return None
