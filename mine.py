# mine.py: builds on baseline.py with BM25 top-3 retrieval and a Skip-LLM rule.
import glob
import json
import re
import time

import yaml
from rank_bm25 import BM25Okapi

from baseline import SYSTEM_PROMPT, call_llm

# Why BM25 over embeddings: our KB has only 17 tiny files, so BM25 needs zero
# extra API calls, zero embedding latency, and is 100% transparent to debug.
HINGLISH_MAP: dict[str, str] = {
    "kitne din": "how long days storage",
    "chalega": "last shelf life",
    "kholne ke baad": "once opened after opening",
    "kholne": "opened open",
    "ke baad": "after",
    "kitna": "how much",
    "kaise banate": "how make brew prepare",
    "kaise": "how make prepare",
    "banate": "make brew prepare",
    "ghar par": "at home",
    "nahi aaya": "not arrived",
    "kahan": "where",
    "mein": "in",
    "hota": "has contains",
}

MEDICAL_KEYWORDS = (
    "pregnant", "pregnancy", "heart", "medicine", "medication",
    "bp", "blood pressure", "doctor", "diabetes", "medical",
)

ORDER_STATUS_PATTERNS = (
    "where is my order", "where's my order", "hasn't arrived",
    "has not arrived", "not arrived", "didn't arrive", "did not arrive",
    "never arrived", "never got my", "delivery status", "order status",
    "track my order", "order nahi aaya", "order kahan",
)

ORDER_HANDOVER_MSG = (
    "I'd be happy to help check your order! Please share your order number "
    "(for example, DB10231), and I'll hand this right over to our support team "
    "to look up the latest status for you."
)


def load_kb_entries() -> list[dict[str, str]]:
    """Load each YAML file in kb/ as a structured entry for BM25 indexing."""
    entries: list[dict[str, str]] = []
    for path in sorted(glob.glob("kb/*.yaml")):
        with open(path, encoding="utf-8") as f:
            data = yaml.safe_load(f)
        entries.append({"id": data["id"], "topic": data["topic"], "text": data["text"]})
    return entries


def normalize_query(question: str) -> str:
    """Append English equivalents for common Hinglish phrases before BM25 scoring."""
    q = question.lower()
    extras = [eng for phrase, eng in HINGLISH_MAP.items() if phrase in q]
    return f"{q} {' '.join(extras)}".strip()


def tokenize(text: str) -> list[str]:
    """Simple alphanumeric lowercase tokenizer for BM25."""
    return re.findall(r"[a-z0-9]+", text.lower())


def is_order_status_question(question: str) -> bool:
    """Detect specific order-tracking queries without hijacking general delivery SLA questions."""
    q = question.lower()
    return any(p in q for p in ORDER_STATUS_PATTERNS)


def retrieve_top_k(
    question: str, entries: list[dict[str, str]], bm25: BM25Okapi, k: int = 3
) -> str:
    """Return top-k KB entries, always keeping kb-003 if medical keywords appear."""
    tokens = tokenize(normalize_query(question))
    scores = bm25.get_scores(tokens)
    ranked = sorted(range(len(entries)), key=lambda i: scores[i], reverse=True)
    selected = ranked[:k]

    # Safety guardrail: always include health-safety (kb-003) on medical questions.
    q_lower = question.lower()
    if any(kw in q_lower for kw in MEDICAL_KEYWORDS):
        safety_idx = next((i for i, e in enumerate(entries) if e["id"] == "kb-003"), None)
        if safety_idx is not None and safety_idx not in selected:
            selected = [safety_idx] + selected[: k - 1]

    return "\n".join(
        f"- id: {entries[i]['id']}\n  topic: {entries[i]['topic']}\n  text: {entries[i]['text']}"
        for i in selected
    )


def answer(question: str, entries: list[dict[str, str]], bm25: BM25Okapi) -> dict:
    """Answer one question using Skip-LLM for order status or BM25 + LLM otherwise."""
    start = time.time()
    if is_order_status_question(question):
        # Skip the LLM completely for live order-status handovers (0 tokens, minimal latency).
        return {
            "question": question,
            "answer": ORDER_HANDOVER_MSG,
            "input_tokens": 0,
            "output_tokens": 0,
            "latency_s": round(time.time() - start, 4),
        }

    top_kb = retrieve_top_k(question, entries, bm25, k=3)
    text, tok_in, tok_out = call_llm(SYSTEM_PROMPT.format(kb=top_kb), question)
    return {
        "question": question,
        "answer": text,
        "input_tokens": tok_in,
        "output_tokens": tok_out,
        "latency_s": round(time.time() - start, 2),
    }


if __name__ == "__main__":
    kb_entries = load_kb_entries()
    corpus = [tokenize(f"{e['topic']} {e['text']}") for e in kb_entries]
    bm25_index = BM25Okapi(corpus)
    questions = [q.strip() for q in open("eval/questions.txt", encoding="utf-8") if q.strip()]
    results = [answer(q, kb_entries, bm25_index) for q in questions]
    with open("results_mine.json", "w", encoding="utf-8") as f:
        json.dump(results, f, indent=2, ensure_ascii=False)
    print("done:", len(results), "questions")
