# Daily Brew — AI Customer Assistant (Part B) & Order Lookup Tool (Part C)

This repository contains the take-home assignment for **Daily Brew**, a D2C coffee brand selling cold brew, roasted coffee beans, and instant coffee.

- **Part B (`baseline.py`, `mine.py`, `measure.py`, `kb/`, `eval/`):** Brew Buddy customer-support assistant optimized for lower token cost and latency without sacrificing answer quality.
- **Part C (`part_c/`):** Internal *"Where is my order?"* Flask + SQLite support lookup tool with synthetic orders/tickets, delayed-shipment and multi-ticket flags, and status-based suggested replies.

---

## 5-Minute Run Instructions

### 1. Setup (both parts)
```bash
python -m venv .venv
.venv\Scripts\activate      # Windows (macOS/Linux: source .venv/bin/activate)
pip install -r requirements.txt
```

### 2. Run Part B (Brew Buddy Eval)
```bash
# Copy .env.example to .env and add your real GEMINI_API_KEY
copy .env.example .env      # macOS/Linux: cp .env.example .env

# 1) Run the full-KB baseline across the 15 questions
python baseline.py

# 2) Run the BM25 + Skip-LLM version
python mine.py

# 3) Print the comparison table and generate eval/review.md
python measure.py
```
Then open `measure.py` to fill in `PRICE_IN_PER_M`, `PRICE_OUT_PER_M`, and `USD_INR` from your provider's pricing page, re-run `python measure.py`, and manually score each answer in `eval/review.md` against `eval/expected.md`.

### 3. Run Part C ("Where is my order?" Tool)
```bash
# 1) Generate 1,000 orders and 60 support tickets (fixed seed)
python part_c/generate_data.py

# 2) Load CSVs into SQLite with B-tree indexes
python part_c/db.py

# 3) Run the 4 pytest unit tests
pytest part_c/ -v

# 4) Launch the Flask web app at http://127.0.0.1:5000
python part_c/app.py
```

---

## Part B: Results & Cost Measurement

> Numbers below are populated after running `baseline.py`, `mine.py`, and `measure.py` with your API key, filling in provider pricing constants, and manually scoring `eval/review.md`.

| Version | Avg input tokens | Avg output tokens | Est. cost per 1,000 questions (Rs) | Avg latency (s) | Good answers (out of 15) |
|---|---|---|---|---|---|
| Baseline | 1233.3 | 39.5 | TODO (fill prices in `measure.py`) | 2.36 | TODO (manual) |
| Mine | 266.0 | 45.5 | TODO (fill prices in `measure.py`) | 2.13 | TODO (manual) |

**Cost formula (in `measure.py`):**
```text
cost_per_question = (avg_input_tokens * PRICE_IN_PER_M + avg_output_tokens * PRICE_OUT_PER_M) / 1_000_000 * USD_INR
est_cost_per_1000 = cost_per_question * 1000
```
*(Pricing constants `PRICE_IN_PER_M`, `PRICE_OUT_PER_M`, and `USD_INR` are kept as explicit `0.0` placeholders in `measure.py` so real provider rates are entered without guessing.)*

---

## Why BM25 + Skip-LLM (`mine.py`)

1. **BM25 Top-3 Retrieval (`rank_bm25`) over Embeddings:** Our knowledge base has 17 small YAML entries (`kb-001.yaml` to `kb-017.yaml`). BM25 runs locally in sub-millisecond time with zero extra embedding API cost, zero embedding latency, and exact keyword transparency. To handle Hinglish queries (like *"Cold brew kholne ke baad kitne din chalega?"*), `mine.py` applies a lightweight Hinglish-to-English synonym map before scoring, and always injects `kb-003` (health-safety) whenever medical keywords appear.
2. **Skip-LLM Rule for Order Status:** Specific order-tracking queries (*"My order hasn't arrived yet"*, *"order nahi aaya"*, *"where is my order"*) cannot be answered by a static KB anyway—they always require asking for the order number and handing over to support. Intercepting those locally returns the handover response with `0` tokens while carefully avoiding general delivery-SLA questions (*"How long does delivery usually take?"*), which still go through BM25 + the LLM.

---

## Bonus: Supporting Daily Brew in Dubai (Without Copy-Pasting)

To expand to Dubai (AED pricing, different delivery SLAs/couriers, and English/Arabic customers) without duplicating the codebase or KB:
- Keep a **shared core KB** (`kb/common/`) for universal entries like brewing ratios (`kb-002`, `kb-006`, `kb-007`), storage guidelines (`kb-001`, `kb-008`), caffeine facts (`kb-005`, `kb-010`), and medical safety (`kb-003`).
- Introduce a **country config file** per market (`config/in.yaml`, `config/ae.yaml`) defining currency (`INR` vs `AED`), delivery SLA & couriers (`Delhivery`/`BlueDart` vs UAE couriers), supported languages (`en` / `ar`), and active promo codes.
- Load **country overlay KB files** (`kb/in/*.yaml`, `kb/ae/*.yaml`) on top of `kb/common/` at startup (using `country` from request context or channel), and localize system/handover templates from the country config—no forked scripts or duplicate brewing docs.

---

## Part C: Scaling to 1 Lakh (100,000) Orders

**Would search still be fast at 1 lakh orders?**  
Yes. `part_c/db.py` loads `orders.csv` into SQLite and creates B-tree indexes on `order_id` (`PRIMARY KEY COLLATE NOCASE`), `customer_phone` (`idx_orders_phone`), `awb` (`idx_orders_awb`), and `created_at` (`idx_orders_created_at`). Searching by phone, order ID, or AWB performs an $O(\log n)$ B-tree index lookup (~17 comparisons for 100,000 rows, staying sub-millisecond), whereas scanning a raw CSV or an unindexed table would require an $O(n)$ full scan and slow down linearly as orders grow.

---

## What I'd Do Next With Another Week

1. **Automated Eval & Regression Suite:** Add an optional LLM-as-a-judge pass (alongside human review) and unit tests for `mine.py`'s retrieval recall, Hinglish normalization, and Skip-LLM edge cases.
2. **Hybrid / Bilingual Retrieval for Scale:** If the KB grows past ~200 entries or adds Arabic, pair BM25 with lightweight multilingual embeddings and add prompt caching for repeated system instructions.
3. **Productionize Part C Support Tool:** Persist ticket replies/status changes (`sent`, `closed`) back to SQLite, integrate live courier tracking webhooks for AWB updates, and add authentication plus CSRF protection before exposing the Flask app internally.
