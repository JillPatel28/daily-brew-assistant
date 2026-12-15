# baseline.py: the naive version. Sends the WHOLE knowledge base every time.
import glob
import json
import os
import time

from dotenv import load_dotenv
from google import genai
from google.genai import errors, types

load_dotenv()

MODEL_NAME = "gemini-3.5-flash-lite"
_CLIENT: genai.Client | None = None


def load_kb() -> str:
    text = ""
    for path in sorted(glob.glob("kb/*")):
        text += open(path, encoding="utf-8").read() + "\n"
    return text


SYSTEM_PROMPT = """You are Brew Buddy, the friendly assistant for Daily Brew coffee.
Answer ONLY using the knowledge base below. If the answer is not in it, say you are not sure and offer to connect the customer to the support team.
Never give medical advice.
KNOWLEDGE BASE:
{kb}
"""


def _get_client() -> genai.Client:
    """Create and cache a single Gemini client so we don't reconnect on every question."""
    global _CLIENT
    if _CLIENT is None:
        api_key = os.getenv("GEMINI_API_KEY", "").strip()
        if not api_key or api_key == "your_gemini_api_key_here":
            raise RuntimeError(
                "GEMINI_API_KEY is missing. Copy .env.example to .env and add your real API key."
            )
        _CLIENT = genai.Client(api_key=api_key)
    return _CLIENT


def call_llm(system: str, user: str) -> tuple[str, int, int]:
    """Call Gemini Flash and return (answer_text, input_tokens, output_tokens) from API usage."""
    client = _get_client()
    # Retry briefly on temporary 429/5xx capacity spikes so a 15-question run finishes cleanly.
    for attempt in range(4):
        try:
            response = client.models.generate_content(
                model=MODEL_NAME,
                contents=user,
                config=types.GenerateContentConfig(
                    system_instruction=system,
                    temperature=0.2,
                ),
            )
            break
        except errors.APIError as exc:
            if exc.code in (429, 500, 503, 504) and attempt < 3:
                time.sleep(2 * (2 ** attempt))
                continue
            raise
    text = (response.text or "").strip()
    usage = response.usage_metadata
    tok_in = int(usage.prompt_token_count or 0) if usage else 0
    # Include thinking tokens if the model emits any so billed output tokens are never undercounted.
    tok_out = (
        int((usage.candidates_token_count or 0) + (getattr(usage, "thoughts_token_count", 0) or 0))
        if usage
        else 0
    )
    return text, tok_in, tok_out


def answer(question: str) -> dict:
    kb = load_kb()
    start = time.time()
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=kb), question)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    results = [answer(q) for q in questions]
    with open("results_baseline.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
