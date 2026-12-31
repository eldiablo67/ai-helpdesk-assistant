"""AI Help Desk Assistant - starter app.

A small Flask app that answers support questions from the files in docs/.
It uses the Google Gemini API when GEMINI_API_KEY is set.
Without a key (or if the API fails), it falls back to a keyword search over the docs.
"""
import json
import os
import re
from datetime import datetime, timezone
from pathlib import Path

import requests
from flask import Flask, jsonify, render_template, request

BASE_DIR = Path(__file__).resolve().parent
DOCS_DIR = BASE_DIR / "docs"
LOG_DIR = BASE_DIR / "logs"
LOG_FILE = LOG_DIR / "questions.jsonl"


def load_env(path: Path) -> None:
    """Load simple KEY=VALUE lines from .env into the environment."""
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


load_env(BASE_DIR / ".env")

app = Flask(__name__)

STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "but", "by", "can", "do", "does",
    "for", "from", "get", "got", "have", "help", "how", "i", "if", "in", "is",
    "it", "its", "me", "my", "need", "no", "not", "of", "on", "or", "please",
    "so", "that", "the", "their", "them", "then", "there", "this", "to", "too",
    "use", "using", "want", "was", "we", "what", "when", "where", "which", "who",
    "why", "will", "with", "you", "your", "after", "again", "also", "cant",
    "cannot", "could", "dont", "doesnt", "im", "ive", "just", "like", "make",
    "more", "now", "one", "out", "over", "s", "t", "up", "very", "working",
    "work", "issue", "problem",
}

SAMPLE_QUESTIONS = [
    "How do I reset my password?",
    "My printer is not printing. What do I do?",
    "How do I connect to the office Wi-Fi?",
    "How do I set up my email on my phone?",
    "How do I connect to the VPN from home?",
]


def load_docs():
    """Read every Markdown file in docs/ and return title, file name and text."""
    docs = []
    if not DOCS_DIR.exists():
        return docs
    for path in sorted(DOCS_DIR.glob("*.md")):
        text = path.read_text(encoding="utf-8").strip()
        if not text:
            continue
        first_line = text.splitlines()[0].lstrip("# ").strip()
        docs.append({"file": path.name, "title": first_line or path.stem, "text": text})
    return docs


DOCS = load_docs()


def tokenize(text):
    return [w for w in re.findall(r"[a-z0-9]+", text.lower()) if len(w) > 1 and w not in STOPWORDS]


def score_docs(question):
    """Simple keyword overlap score between the question and each doc."""
    q_tokens = set(tokenize(question))
    scored = []
    for doc in DOCS:
        doc_tokens = tokenize(doc["text"])
        if not doc_tokens:
            continue
        counts = {}
        for token in doc_tokens:
            counts[token] = counts.get(token, 0) + 1
        score = 0.0
        for token in q_tokens:
            if token in counts:
                score += 1.0 + min(counts[token], 5) * 0.15
        title_tokens = set(tokenize(doc["title"]))
        score += 0.8 * len(q_tokens & title_tokens)
        if score > 0:
            scored.append((score, doc))
    scored.sort(key=lambda item: item[0], reverse=True)
    return scored


def best_passage(doc, question):
    """Pick the paragraph from a doc that best matches the question."""
    q_tokens = set(tokenize(question))
    blocks = [b.strip() for b in re.split(r"\n\s*\n", doc["text"]) if b.strip()]
    scored = []
    for index, block in enumerate(blocks):
        if block.startswith("# "):
            continue
        overlap = len(q_tokens & set(tokenize(block)))
        scored.append((overlap, -index, block))
    scored.sort(reverse=True)
    top = [block for overlap, _, block in scored[:1] if overlap > 0]
    if not top:
        body = [b for b in blocks if not b.startswith("# ")]
        top = body[:1]
    return "\n\n".join(top).strip()


def build_prompt(question, top_docs):
    parts = []
    for doc in top_docs:
        parts.append(f"### {doc['title']} ({doc['file']})\n{doc['text']}")
    context = "\n\n".join(parts)
    return (
        "You are a friendly IT help desk assistant. Answer the user's question using ONLY "
        "the help documents below. Keep the answer short and clear. Use simple words. "
        "Give numbered steps when it helps. If the documents do not contain the answer, "
        "say: 'I could not find this in the help docs. Please contact the IT team.' "
        "Never invent steps that are not in the documents.\n\n"
        f"HELP DOCUMENTS:\n{context}\n\n"
        f"USER QUESTION: {question}\n\n"
        "Answer:"
    )


def ask_gemini(question, top_docs):
    """Call the Gemini API. Returns (answer, error_code)."""
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        return None, "no-key"

    model = os.environ.get("GEMINI_MODEL", "gemini-3.8-flash").strip() or "gemini-3.8-flash"
    url = f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent"
    payload = {
        "contents": [{"parts": [{"text": build_prompt(question, top_docs)}]}],
        "generationConfig": {"temperature": 0.2, "maxOutputTokens": 400},
    }
    headers = {"x-goog-api-key": api_key, "Content-Type": "application/json"}

    try:
        response = requests.post(url, json=payload, headers=headers, timeout=25)
        response.raise_for_status()
        data = response.json()
        answer = data["candidates"][0]["content"]["parts"][0]["text"].strip()
        if not answer:
            return None, "empty-answer"
        return answer, None
    except Exception as exc:  # keep the demo alive on any API error
        app.logger.warning("Gemini request failed: %s", exc)
        return None, "api-error"


def log_event(event):
    try:
        LOG_DIR.mkdir(exist_ok=True)
        with LOG_FILE.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    except OSError:
        pass


@app.route("/")
def index():
    return render_template(
        "index.html",
        sample_questions=SAMPLE_QUESTIONS,
        doc_titles=[doc["title"] for doc in DOCS],
        ai_ready=bool(os.environ.get("GEMINI_API_KEY", "").strip()),
    )


@app.route("/api/ask", methods=["POST"])
def api_ask():
    payload = request.get_json(silent=True) or {}
    question = str(payload.get("question", "")).strip()

    if not question:
        return jsonify({"error": "Please type a question."}), 400
    if len(question) > 500:
        return jsonify({"error": "Please keep the question under 500 characters."}), 400

    scored = score_docs(question)
    top_docs = [doc for _, doc in scored[:2]]

    mode = "search"
    notice = None
    sources = [{"title": doc["title"], "file": doc["file"]} for doc in top_docs]

    if top_docs:
        answer, error = ask_gemini(question, top_docs)
        if answer:
            mode = "ai"
        else:
            passage = best_passage(top_docs[0], question)
            if error == "no-key":
                notice = "No GEMINI_API_KEY set, so this answer comes from a simple keyword search."
            else:
                notice = "The AI service could not be reached, so this answer comes from a simple keyword search."
            answer = (
                f"Here is the closest match from the help docs ({top_docs[0]['title']}):\n\n{passage}"
            )
    else:
        sources = []
        answer = (
            "I could not find this in the help docs. Please contact the IT team.\n\n"
            "Try different words, or ask about password reset, printer, Wi-Fi, email, VPN, "
            "shared drives, or a slow computer."
        )

    log_event(
        {
            "type": "question",
            "ts": datetime.now(timezone.utc).isoformat(),
            "question": question,
            "mode": mode,
            "sources": [doc["file"] for doc in top_docs],
            "answer": answer[:2000],
        }
    )

    return jsonify({"answer": answer, "sources": sources, "mode": mode, "notice": notice})


@app.route("/api/feedback", methods=["POST"])
def api_feedback():
    payload = request.get_json(silent=True) or {}
    log_event(
        {
            "type": "feedback",
            "ts": datetime.now(timezone.utc).isoformat(),
            "question": str(payload.get("question", ""))[:500],
            "helpful": bool(payload.get("helpful")),
        }
    )
    return jsonify({"ok": True})


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "5000"))
    app.run(host="0.0.0.0", port=port, debug=False)
