"""
Micro-Business Financial Workflow Assistant
Buildathon 01 - Challenge 04 (Fintech)

Backend: Flask + local Ollama runtime (no cloud/paid AI APIs).
Run `ollama serve` and pull a model (see README) before starting this app.
"""

import json
import os
import re
import statistics
import uuid
from datetime import datetime, timezone

import requests
from flask import Flask, jsonify, render_template, request

app = Flask(__name__)

# ---------------------------------------------------------------------------
# Config
# ---------------------------------------------------------------------------

OLLAMA_HOST = os.environ.get("OLLAMA_HOST", "http://localhost:11434")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "llama3.1:8b")
DATA_DIR = os.path.join(os.path.dirname(__file__), "data")

EXPENSE_CATEGORIES = [
    "Office Supplies", "Software & Subscriptions", "Travel & Fuel",
    "Meals & Entertainment", "Hardware & Equipment", "Groceries",
    "Professional Services", "Utilities", "Airtime & Communication", "Other",
]

VAT_STATUSES = {"vat_inclusive_standard", "vat_exempt_or_none", "unknown"}
CONFIDENCE_LEVELS = {"low", "medium", "high"}

# In-memory ledger (kept simple on purpose — this is a hackathon MVP, not a DB).
LEDGER = []

# ---------------------------------------------------------------------------
# Ollama client
# ---------------------------------------------------------------------------

class OllamaError(Exception):
    pass


def call_ollama(system_prompt: str, user_prompt: str, retry_hint: str = None) -> dict:
    """Call the local Ollama chat endpoint and parse a JSON object from the reply.

    Raises OllamaError with a human-readable message on connection failure
    or on unparseable output after one corrective retry.
    """
    messages = [
        {"role": "system", "content": system_prompt},
        {"role": "user", "content": user_prompt},
    ]
    if retry_hint:
        messages.append({"role": "user", "content": retry_hint})

    try:
        resp = requests.post(
            f"{OLLAMA_HOST}/api/chat",
            json={
                "model": OLLAMA_MODEL,
                "messages": messages,
                "format": "json",
                "stream": False,
                "options": {"temperature": 0.1},
            },
            timeout=90,
        )
    except requests.exceptions.ConnectionError as exc:
        raise OllamaError(
            f"Can't reach Ollama at {OLLAMA_HOST}. Is `ollama serve` running?"
        ) from exc
    except requests.exceptions.Timeout as exc:
        raise OllamaError("The local model timed out. Try a smaller model or shorter input.") from exc

    if resp.status_code == 404:
        raise OllamaError(
            f"Model '{OLLAMA_MODEL}' not found on this Ollama instance. "
            f"Run `ollama pull {OLLAMA_MODEL}` first."
        )
    if not resp.ok:
        raise OllamaError(f"Ollama returned an error (HTTP {resp.status_code}).")

    content = resp.json().get("message", {}).get("content", "")
    try:
        return json.loads(content)
    except (json.JSONDecodeError, TypeError):
        match = re.search(r"\{.*\}", content, re.DOTALL)
        if match:
            try:
                return json.loads(match.group(0))
            except json.JSONDecodeError:
                pass
        raise OllamaError("MALFORMED_JSON")


def call_ollama_with_retry(system_prompt: str, user_prompt: str) -> dict:
    try:
        return call_ollama(system_prompt, user_prompt)
    except OllamaError as exc:
        if str(exc) != "MALFORMED_JSON":
            raise
        # One corrective retry: be blunt about the requirement.
        return call_ollama(
            system_prompt,
            user_prompt,
            retry_hint="Your previous reply was not valid JSON. Respond with ONLY a single "
                        "valid JSON object, no prose, no markdown fences.",
        )


# ---------------------------------------------------------------------------
# Deterministic financial logic (never delegated to the model)
# ---------------------------------------------------------------------------

def compute_vat(total, vat_status):
    """VAT = Total x 15 / 115, for VAT-inclusive totals only. Deterministic, not AI."""
    if vat_status != "vat_inclusive_standard" or not isinstance(total, (int, float)):
        return None, None
    vat_amount = round(total * 15 / 115, 2)
    excl_amount = round(total - vat_amount, 2)
    return vat_amount, excl_amount


def detect_duplicate_candidates(transactions):
    """Deterministic pre-pass: exact merchant+date+total matches."""
    seen = {}
    candidates = []
    for t in transactions:
        key = (
            (t.get("merchant") or "").strip().lower(),
            (t.get("date") or "").strip(),
            t.get("total"),
        )
        if key[0] and key[2] is not None and key in seen:
            candidates.append({"ids": [seen[key], t["id"]], "reason": "identical merchant, date, and total"})
        else:
            seen[key] = t["id"]
    return candidates


def detect_outlier_candidates(transactions):
    """Deterministic pre-pass: totals far from the median of this batch only."""
    totals = [t["total"] for t in transactions if isinstance(t.get("total"), (int, float))]
    if len(totals) < 3:
        return []
    med = statistics.median(totals)
    threshold = max(med * 4, 500)
    return [
        {"id": t["id"], "total": t["total"], "median_of_batch": med}
        for t in transactions
        if isinstance(t.get("total"), (int, float)) and t["total"] > threshold
    ]


def detect_recurring_candidates(transactions):
    """Deterministic pre-pass: same merchant + same amount appearing 2+ times (subscriptions)."""
    groups = {}
    for t in transactions:
        key = ((t.get("merchant") or "").strip().lower(), t.get("total"))
        if key[0] and key[1] is not None:
            groups.setdefault(key, []).append(t["id"])
    return [
        {"ids": ids, "merchant": key[0], "total": key[1]}
        for key, ids in groups.items() if len(ids) >= 2
    ]


# ---------------------------------------------------------------------------
# Prompts
# ---------------------------------------------------------------------------

EXTRACTION_SYSTEM_PROMPT = f"""You are a financial data extraction assistant for a South African \
micro-business bookkeeping tool. You will be given one or more pasted receipts or invoices \
(free text, informal or formal, separated by "---").

For EACH distinct transaction you find, extract:
- merchant (string, or null if genuinely not stated)
- date (string as written, or null if not stated)
- total (number in ZAR, or null if not stated or unreadable)
- vat_status: one of "vat_inclusive_standard" (a normal 15% VAT-inclusive total), \
"vat_exempt_or_none" (explicitly no VAT / not VAT registered / VAT-exempt item), or \
"unknown" (not enough information to tell)
- expense_category: your best single guess from this list: {EXPENSE_CATEGORIES}
- confidence: "high", "medium", or "low" based on how clear the source text was
- issues: a list of short strings describing anything missing, ambiguous, conflicting, or \
inconsistent in THIS transaction (e.g. "total not stated", "two different totals given", \
"date missing"). Empty list if none.

Rules:
- Never invent a merchant, date, or total that isn't in the text. Use null and add an issue instead.
- Do NOT calculate VAT yourself — that is handled separately by deterministic code. Just classify vat_status.
- If a record gives conflicting totals (e.g. excl-VAT and incl-VAT figures that don't reconcile at 15%), \
set vat_status to "vat_inclusive_standard" if a clear VAT-inclusive total is present, but add an issue \
describing the conflict.
- Respond with ONLY a single JSON object of this exact shape, nothing else:
{{"transactions": [{{"merchant": ..., "date": ..., "total": ..., "vat_status": ..., \
"expense_category": ..., "confidence": ..., "issues": [...]}}], "reasoning_summary": "one or two \
sentences on what you found and any judgment calls you made"}}
"""

INSIGHTS_SYSTEM_PROMPT = """You are reviewing a small business's approved expense ledger for a \
South African micro-business. You are given the full list of ledger transactions, plus a set of \
deterministic candidate flags already computed by code (possible duplicates, possible recurring \
subscriptions, possible outliers).

Your job: write clear, human-readable insights ONLY about patterns actually present in the given \
transactions. Do not invent historical trends, seasonal comparisons, or figures not present in the \
data you were given — you have no data beyond this ledger.

For each insight, cite the specific transaction id(s) it is based on as evidence.

Respond with ONLY a single JSON object of this exact shape, nothing else:
{"insights": [{"type": "duplicate|mismatch|unusual_value|pattern", "summary": "one clear sentence", \
"evidence_transaction_ids": ["..."], "confidence": "low|medium|high"}]}

If there is genuinely nothing noteworthy, return {"insights": []}.
"""


def build_extraction_user_prompt(raw_text: str) -> str:
    return f"Pasted records:\n\n{raw_text.strip()}"


def build_insights_user_prompt(transactions, dup_candidates, outlier_candidates, recurring_candidates) -> str:
    ledger_view = [
        {
            "id": t["id"], "merchant": t.get("merchant"), "date": t.get("date"),
            "total": t.get("total"), "vat_status": t.get("vat_status"),
            "expense_category": t.get("expense_category"),
        }
        for t in transactions
    ]
    return (
        "Ledger transactions:\n" + json.dumps(ledger_view, indent=2) +
        "\n\nDeterministic candidate flags (verify and explain, don't blindly trust):\n" +
        json.dumps({
            "possible_duplicates": dup_candidates,
            "possible_outliers": outlier_candidates,
            "possible_recurring_subscriptions": recurring_candidates,
        }, indent=2)
    )


# ---------------------------------------------------------------------------
# Validation
# ---------------------------------------------------------------------------

def normalize_transaction(raw: dict) -> dict:
    """Coerce/validate one AI-extracted transaction into our schema. Never trust blindly."""
    issues = list(raw.get("issues") or [])

    merchant = raw.get("merchant")
    if merchant is not None and not isinstance(merchant, str):
        merchant = None
        issues.append("merchant field had an unexpected type; discarded")

    date = raw.get("date")
    if date is not None and not isinstance(date, str):
        date = None
        issues.append("date field had an unexpected type; discarded")

    total = raw.get("total")
    if total is not None:
        try:
            total = round(float(total), 2)
        except (TypeError, ValueError):
            issues.append(f"total field was unparseable ({raw.get('total')!r}); discarded")
            total = None
    if total is None:
        issues.append("total not stated — cannot compute VAT or add to ledger until corrected")

    vat_status = raw.get("vat_status")
    if vat_status not in VAT_STATUSES:
        issues.append(f"unrecognised vat_status ({vat_status!r}); defaulted to unknown")
        vat_status = "unknown"

    category = raw.get("expense_category")
    if category not in EXPENSE_CATEGORIES:
        if category:
            issues.append(f"model suggested an off-list category ({category!r}); mapped to Other")
        category = "Other"

    confidence = raw.get("confidence")
    if confidence not in CONFIDENCE_LEVELS:
        confidence = "low"
        issues.append("confidence not provided by model; defaulted to low")

    if not merchant:
        issues.append("merchant not stated")
    if not date:
        issues.append("date not stated")

    vat_amount, vat_excl = compute_vat(total, vat_status)

    validation_status = "requires_review" if issues or confidence == "low" else "ok"

    return {
        "id": uuid.uuid4().hex[:8],
        "merchant": merchant,
        "date": date,
        "total": total,
        "vat_status": vat_status,
        "vat_amount": vat_amount,
        "vat_excl_amount": vat_excl,
        "expense_category": category,
        "confidence": confidence,
        "issues": issues,
        "validation_status": validation_status,
        "human_approval_required": True,
        "in_ledger": False,
    }


# ---------------------------------------------------------------------------
# Routes
# ---------------------------------------------------------------------------

@app.route("/")
def index():
    return render_template("index.html", model=OLLAMA_MODEL, host=OLLAMA_HOST)


@app.route("/api/samples")
def get_samples():
    with open(os.path.join(DATA_DIR, "sample_records.json"), encoding="utf-8") as f:
        return jsonify(json.load(f))


@app.route("/api/extract", methods=["POST"])
def extract():
    raw_text = (request.json or {}).get("raw_text", "").strip()
    if not raw_text:
        return jsonify({"error": "No input provided. Paste or select at least one record."}), 400

    try:
        result = call_ollama_with_retry(
            EXTRACTION_SYSTEM_PROMPT, build_extraction_user_prompt(raw_text)
        )
    except OllamaError as exc:
        msg = "The model's response couldn't be parsed as valid JSON, even after a retry." \
            if str(exc) == "MALFORMED_JSON" else str(exc)
        return jsonify({"error": msg}), 502

    ai_transactions = result.get("transactions")
    if not isinstance(ai_transactions, list) or not ai_transactions:
        return jsonify({
            "error": "The model didn't return any transactions. Try rephrasing the input, "
                     "or check it actually contains receipt/invoice details."
        }), 502

    transactions = [normalize_transaction(t) for t in ai_transactions]
    return jsonify({
        "transactions": transactions,
        "reasoning_summary": result.get("reasoning_summary", ""),
        "model": OLLAMA_MODEL,
    })


@app.route("/api/ledger", methods=["GET"])
def get_ledger():
    return jsonify({"ledger": LEDGER})


@app.route("/api/ledger/add", methods=["POST"])
def add_to_ledger():
    txn = (request.json or {}).get("transaction")
    if not isinstance(txn, dict) or txn.get("total") is None:
        return jsonify({"error": "Transaction is missing a total — fix it before approving."}), 400
    txn["in_ledger"] = True
    txn["approved_at"] = datetime.now(timezone.utc).isoformat()
    LEDGER.append(txn)
    return jsonify({"ledger": LEDGER})


@app.route("/api/ledger/clear", methods=["POST"])
def clear_ledger():
    LEDGER.clear()
    return jsonify({"ledger": LEDGER})


@app.route("/api/insights", methods=["POST"])
def insights():
    if not LEDGER:
        return jsonify({"error": "Ledger is empty — approve at least one transaction first."}), 400

    dup_candidates = detect_duplicate_candidates(LEDGER)
    outlier_candidates = detect_outlier_candidates(LEDGER)
    recurring_candidates = detect_recurring_candidates(LEDGER)

    try:
        result = call_ollama_with_retry(
            INSIGHTS_SYSTEM_PROMPT,
            build_insights_user_prompt(LEDGER, dup_candidates, outlier_candidates, recurring_candidates),
        )
    except OllamaError as exc:
        msg = "The model's response couldn't be parsed as valid JSON, even after a retry." \
            if str(exc) == "MALFORMED_JSON" else str(exc)
        return jsonify({"error": msg}), 502

    ai_insights = result.get("insights")
    if not isinstance(ai_insights, list):
        ai_insights = []

    ledger_ids = {t["id"] for t in LEDGER}
    clean_insights = []
    for ins in ai_insights:
        evidence = [i for i in (ins.get("evidence_transaction_ids") or []) if i in ledger_ids]
        if not evidence:
            continue  # no verifiable evidence in our own ledger -> drop it, don't show ungrounded claims
        clean_insights.append({
            "type": ins.get("type", "pattern"),
            "summary": ins.get("summary", ""),
            "evidence_transaction_ids": evidence,
            "confidence": ins.get("confidence") if ins.get("confidence") in CONFIDENCE_LEVELS else "low",
        })

    return jsonify({
        "insights": clean_insights,
        "candidates_detected": {
            "duplicates": len(dup_candidates),
            "outliers": len(outlier_candidates),
            "recurring": len(recurring_candidates),
        },
    })


if __name__ == "__main__":
    app.run(debug=False, port=5050)
