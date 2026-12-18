"""Open questions go to Gemini."""
from google import genai
from google.genai import types

from config import GEMINI_API_KEY, GEMINI_MODEL, SYSTEM_INSTRUCTION

client = None


def ask(question, history):
    global client
    if client is None:
        client = genai.Client(
            api_key=GEMINI_API_KEY,
            http_options=types.HttpOptions(api_version="v1beta", timeout=20000))

    chat = [{"role": "user" if m["role"] == "user" else "model",
             "parts": [{"text": m["message"]}]} for m in history]
    chat.append({"role": "user", "parts": [{"text": question}]})

    reply = client.models.generate_content(
        model=GEMINI_MODEL, contents=chat,
        config=types.GenerateContentConfig(
            system_instruction=SYSTEM_INSTRUCTION,
            thinking_config=types.ThinkingConfig(thinking_level="minimal")))
    return (reply.text or "").strip() or "My circuits came up empty. Try asking another way."
