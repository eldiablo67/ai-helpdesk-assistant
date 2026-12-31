# AI Help Desk Assistant

A small chat app that answers IT support questions using your own help documents. It sends the question and the best matching docs to the Google Gemini API, and shows the answer with a source file under it. Without an API key, it still works as a keyword search.

## Features

- Chat page with a welcome screen and suggested questions
- 7 sample help docs (password reset, printer, Wi-Fi, email, VPN, shared drives, slow computer)
- AI answers built only from the docs (it says "I could not find this" when the answer is not there)
- Source file shown under each answer
- "Helpful / Not helpful" feedback buttons
- Every question and feedback is saved to `logs/questions.jsonl`
- Works without an API key in search-only mode

## Quick start

```bash
# 1. Go to the project folder
cd ai-helpdesk-assistant

# 2. Create and turn on a virtual environment
python -m venv .venv
# Windows:
.venv\Scripts\activate
# Mac or Linux:
source .venv/bin/activate

# 3. Install the packages
pip install -r requirements.txt

# 4. Add your API key
# Copy .env.example to .env, then paste your key after GEMINI_API_KEY=
# Free key: https://aistudio.google.com/apikey

# 5. Start the app
python app.py
```

Open http://localhost:5000 in your browser.

If you do not add a key, the app starts in search-only mode and still works.

## How it works

1. The question is scored against every doc in `docs/` by shared keywords. The top 2 docs win.
2. The app builds a prompt with those docs and a rule: answer only from these documents.
3. It calls the Gemini API and shows the answer with the source file.
4. If the API fails or there is no key, it shows the best matching paragraph instead.

## Add your own help docs

Put a Markdown file in `docs/`. Start with a `# Title` on the first line. The app picks it up on restart. No other change is needed.

## Change the model

Set `GEMINI_MODEL` in `.env`. The default is `gemini-3.8-flash`. If your account cannot use it, try another free model such as `gemini-helium` or `gemini-3.5-flash-lite`.

## Project files

- `app.py` – Flask server, doc search, Gemini call, logging
- `docs/` – the help documents
- `templates/index.html` – chat page
- `static/styles.css` – page styles (light theme)
- `static/app.js` – chat logic, calls `/api/ask` and `/api/feedback`
- `.env.example` – copy to `.env` and add your key

## Keep your key safe

The key stays in `.env` on the server. It is never sent to the browser. `.env` is in `.gitignore`, so do not commit it.

## How to talk about this on your resume

- Built an AI help-desk assistant with Python, Flask and the Gemini API that answers support questions from a 7-document knowledge base.
- Added keyword search that picks the best help docs, then constrained the model to answer only from those docs to reduce wrong answers.
- Added source citations, answer feedback and question logging for quality review.
- Built a fallback search mode so the app still works when the AI service is unavailable.
