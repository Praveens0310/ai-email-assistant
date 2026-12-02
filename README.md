# ✉️ AI Email Assistant

Draft, reply to, and summarise emails with tone control — a Streamlit app
with an optional OpenAI backend and an optional read-only Gmail module.

Inspired by tutorial: https://youtu.be/F4HquZdgKk4

## What it does

| Feature | How it works |
| --- | --- |
| **Draft an email** | Type a purpose + bullet points; get a complete email (greeting, body, sign-off). |
| **Reply to a thread** | Paste an email thread; get a reply that answers the questions in it. |
| **Summarise a long email** | Paste a long email; get a short bullet summary (2–5 sentences, your choice). |
| **Tone selector** | Professional, Friendly, Concise, or Formal — applies to drafts and replies. |
| **Subject lines** | Three subject-line suggestions for every draft, matched to the tone. |

## Two modes (shown in the sidebar)

- **LLM mode (OpenAI)** — when `OPENAI_API_KEY` is set, drafting, replies,
  summaries and subjects use OpenAI (`gpt-4o-mini` by default, overridable
  with `OPENAI_MODEL`) via `langchain-openai`.
- **Offline mode (template-based)** — when no key is set, the app still works
  fully: template-based drafting and extractive summarisation (word-frequency
  scoring, headers stripped). The demo never crashes without a key.

If the LLM call fails for any reason, the app falls back to offline mode
automatically.

## Tech stack

- Python 3.10+
- Streamlit — web UI
- langchain-openai — optional LLM backend (only used when a key is set)
- python-dotenv — loads `.env` locally
- Google API client — optional, only for the Gmail module

## Setup

```bash
git clone https://github.com/Praveens0310/ai-email-assistant.git
cd ai-email-assistant
python -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt
```

Optional — enable LLM mode:

```bash
cp .env.example .env
# edit .env and set OPENAI_API_KEY=sk-...
```

## How to run

```bash
streamlit run app.py
```

Open the URL Streamlit prints (usually http://localhost:8501).

## How each feature works

1. **Draft** — the Draft tab takes a purpose, optional recipient name and
   bullet points. In LLM mode the prompt includes the tone instruction;
   offline, bullets are turned into sentences, wrapped with a tone-matched
   opener ("I hope you're doing well." / "Hope you're having a great day!" /
   none for Concise) and sign-off, and the body is one paragraph per point
   (a bullet list for Concise, "Please note that…" phrasing for Formal).
   The draft can be downloaded as a `.txt` file.
2. **Reply** — the most recent message in the pasted thread is extracted
   (common reply separators are stripped), its questions are detected, and
   the reply acknowledges each one and applies any extra instructions you
   typed. In LLM mode the whole thread is sent to the model instead.
3. **Summarise** — headers (From/To/Date/Subject) are stripped, sentences
   are scored by content-word frequency, and the top N are returned in
   original order as bullets. In LLM mode the model summarises instead.
4. **Tone** — one selector in the sidebar drives both drafting and replies.
5. **Subjects** — three templates per tone in offline mode (topic shortened
   to its first six words, dangling articles/prepositions trimmed);
   LLM-generated in LLM mode.

## Optional Gmail module (`gmail_client.py`)

Read-only. Lets you list your recent inbox messages (subject, sender,
snippet) instead of pasting emails. It is **not required** to run the app.

1. In Google Cloud Console, enable the Gmail API and create OAuth 2.0
   desktop-app credentials; download them as `credentials.json` into this
   folder (it is git-ignored — never commit it).
2. `pip install google-api-python-client google-auth-oauthlib`
3. `python gmail_client.py` once to complete the OAuth flow; a local
   `token.json` is created for reuse.

Scope is `gmail.readonly` — nothing is sent, deleted or modified.

## Sample data

`sample_data/` contains two fictional email threads
(`thread_extension_request.txt`, `thread_interview_schedule.txt`) and
`expected_outputs.md` with the reference draft / reply / summaries /
subject lines produced in offline mode.

## Honest limits

- Offline mode is template-based: drafts follow fixed structures and
  replies use placeholder acknowledgements ("I will confirm the details…")
  rather than real answers — set an API key for genuinely contextual output.
- Extractive summarisation picks sentences from the original text; it does
  not paraphrase or understand nuance.
- The reply parser handles common thread formats, not every mail client's
  quoting style.
- LLM output quality depends on the model and key; API calls cost money
  per OpenAI pricing.

## Privacy

- Pasted emails are processed in memory only and are **never stored**,
  logged or sent anywhere except to the OpenAI API when LLM mode is on.
- No credentials are hard-coded. `.env`, `credentials.json` and `token.json`
  are git-ignored; only `.env.example` (with an empty key) is committed.
- The Gmail module is optional and read-only; it never sends mail.

## License

MIT — free to use and modify.
