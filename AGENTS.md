# Daily Brew — Agent & Project Guide

## Project Overview
Daily Brew is a take-home assignment for a Tech Intern role for a made-up D2C coffee brand ("Daily Brew"). It covers two parts:
- **Part B (Mandatory):** Brew Buddy customer-support assistant backed by a YAML knowledge base (`kb/`), an evaluation pipeline (`eval/`), a baseline full-context LLM script (`baseline.py`), an optimized BM25 + skip-LLM version (`mine.py`), and a cost/latency measurement script (`measure.py`).
- **Part C:** "Where is my order?" internal support lookup tool (`part_c/`) using SQLite and a single-page Flask web app with synthetic orders/tickets, order-delay and multi-ticket flags, and status-based suggested replies.

## Folder Structure
```text
daily-brew/
├── AGENTS.md           # Project instructions, conventions, and hard rules
├── README.md           # Setup, run instructions, results, and design notes
├── AI_NOTES.md         # Human-authored reflection template on AI mistakes/decisions
├── .env.example        # Environment variable template (no real keys)
├── .gitignore          # Git ignore rules (.env, caches, local DBs)
├── requirements.txt    # Minimal Python dependencies
├── baseline.py         # Baseline full-KB assistant (Part B)
├── mine.py             # BM25 retrieval + skip-LLM assistant (Part B)
├── measure.py          # Token, cost, and latency comparison script (Part B)
├── kb/                 # Knowledge base YAML entries (kb-001.yaml ... kb-017.yaml)
├── eval/               # 15 eval questions, expected criteria, and manual review sheet
├── ai-logs/            # Saved AI conversation logs
└── part_c/             # SQLite + Flask order lookup and support tool (Part C)
```

## Conventions
- **Python:** Python 3.11+ with type hints, small single-purpose functions, and minimal dependencies.
- **Readability:** Keep code simple and clear so every line can be explained in a live interview; add short comments explaining *why*, not just *what*.
- **Build on baseline:** `mine.py` imports from `baseline.py` instead of duplicating or rewriting it from scratch.
- **Reproducibility:** Use fixed random seeds and fixed reference dates (e.g., `TODAY = "2026-12-10"`) in synthetic data and tests.

## How to Run
```bash
# 1. Create and activate a virtual environment, then install dependencies
python -m venv .venv
.venv\Scripts\activate      # Windows (or source .venv/bin/activate on macOS/Linux)
pip install -r requirements.txt

# 2. Configure API key
copy .env.example .env      # Fill in GEMINI_API_KEY (or GROQ_API_KEY)

# 3. Part B: Run baseline, improved version, and measurement
python baseline.py
python mine.py
python measure.py

# 4. Part C: Generate data, load SQLite, run tests, and start Flask app
python part_c/generate_data.py
python part_c/db.py
pytest part_c/
python part_c/app.py
```

## Do Not List (Hard Rules)
- **Do NOT commit API keys** to the repository. Always use `.env` (gitignored) and read `GEMINI_API_KEY` (or `GROQ_API_KEY`) from environment variables.
- **Do NOT fabricate numbers.** Token counts must come directly from the LLM API's real usage metadata. Prices must use placeholder constants (`PRICE_IN_PER_M`, `PRICE_OUT_PER_M`, `USD_INR`) for manual entry from the provider's pricing page—never guess them.
- **Do NOT fill in the "Good answers" column** in `measure.py` or `eval/review.md`; scoring is done manually.
- **Do NOT write fake mistakes in `AI_NOTES.md`.** Keep it as a template with TODO placeholders for real human observations.
- **Do NOT rewrite `baseline.py` from scratch** in `mine.py`; import and build on top of it.
- **Do NOT exceed budget.** Keep total API spend well under Rs 200—only run the LLM on the 15 eval questions (plus a few retries if needed).
- **Do NOT give medical advice** in any KB entry, prompt, or fallback response.
