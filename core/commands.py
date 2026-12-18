"""Commands the robot handles itself. The whole sentence has to match."""
import re

from skills import system, timer, weather

NAME = r"(?:r ?2(?: ?d ?2)?|are two(?: d two)?|artoo(?: detoo)?)"
NUMBER = r"(\d+|an?|one|two|three|four|five|ten|fifteen|twenty|thirty)"
UNIT = r"(second|minute|hour)s?"
CITY = r"(?: in ([a-zæøå .-]+?))?"
NOW = r"(?: today| now| right now| outside| like)*"


def clean(text):
    text = text.lower().replace("’", "'").replace("-", " ")
    text = re.sub(r"[?!,.]", "", text)
    text = re.sub(rf"^(?:(?:hey|ok|okay|{NAME}) )+", "", text.strip())
    text = re.sub(r"^(?:please|can you|could you|will you) (?:please )?", "", text)
    text = re.sub(r"^(?:tell me|give me) (?=the|what)", "", text)
    return re.sub(r" please$", "", text).strip()


def is_goodbye(text):
    return bool(re.fullmatch(
        rf"(?:thanks|thank you)(?: (?:so much|a lot|{NAME}))*|goodbye(?: {NAME})?|never ?mind|go to sleep",
        clean(text)))


COMMANDS = [
    (r"(?:(?:what )?time is it|what(?:'s| is) the time|the time)" + NOW,
     lambda: timer.get_time()),
    (r"(?:what(?:'s| is) (?:the date|today's date)|what day is it|the date)" + NOW,
     lambda: timer.get_date()),
    (r"(?:what(?:'s| is)|how(?:'s| is))? ?the (?:weather|temperature)" + NOW + CITY + NOW,
     lambda city: weather.get_weather(city and city.title())),
    (rf"(?:set|start) (?:a |an )?timer (?:for |of |to )?{NUMBER} {UNIT}",
     timer.set_timer),
    (rf"(?:set|start) (?:a |an )?{NUMBER} {UNIT} timer", timer.set_timer),
    (r"(?:stop|cancel|delete) (?:the |my |all )?timers?", lambda: timer.cancel()),
    (r"how (?:much time|long)(?: is)? left(?: on (?:the|my) timer)?", lambda: timer.time_left()),
    (r"(?:system status|status report|how hot are you|how are your systems)",
     lambda: system.spoken_status()),
]


def handle(text):
    """Returns the answer, or None if this is a question for Gemini."""
    text = clean(text)
    for pattern, action in COMMANDS:
        match = re.fullmatch(pattern, text)
        if match:
            return action(*match.groups())
    return None
