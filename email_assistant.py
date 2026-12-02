"""
email_assistant.py — core logic for the AI Email Assistant.

Drafts, replies and summarises emails. Two modes:

* LLM mode  — uses OpenAI (via langchain-openai) when an OPENAI_API_KEY
  is available. More natural, context-aware output.
* Offline mode — template-based drafting + extractive summarisation.
  Works with no key and no network, so the demo never crashes.

Nothing in this module stores email anywhere. Functions are pure:
text in, text out.
"""

from __future__ import annotations

import os
import re
import textwrap
from dataclasses import dataclass

TONES = ("professional", "friendly", "concise", "formal")

# ---------------------------------------------------------------------------
# Mode detection
# ---------------------------------------------------------------------------

def llm_available() -> bool:
    """True when an OpenAI key is set AND langchain-openai is importable."""
    if not os.getenv("OPENAI_API_KEY"):
        return False
    try:
        import langchain_openai  # noqa: F401
    except Exception:
        return False
    return True


def active_mode() -> str:
    return "LLM (OpenAI)" if llm_available() else "Offline (template-based)"


# ---------------------------------------------------------------------------
# LLM helpers
# ---------------------------------------------------------------------------

def _llm_complete(system_prompt: str, user_prompt: str) -> str:
    """One chat completion via langchain-openai. Raises on failure."""
    from langchain_openai import ChatOpenAI

    model = os.getenv("OPENAI_MODEL", "gpt-4o-mini")
    llm = ChatOpenAI(model=model, temperature=0.7)
    messages = [
        ("system", system_prompt),
        ("user", user_prompt),
    ]
    return llm.invoke(messages).content.strip()


# ---------------------------------------------------------------------------
# Tone helpers (shared by both modes)
# ---------------------------------------------------------------------------

_TONE_OPENERS = {
    "professional": "I hope you're doing well.",
    "friendly": "Hope you're having a great day!",
    "concise": "",
    "formal": "I hope this email finds you well.",
}

_TONE_CLOSINGS = {
    "professional": "Best regards,",
    "friendly": "Thanks so much,",
    "concise": "Thanks,",
    "formal": "Yours sincerely,",
}

_TONE_INSTRUCTIONS = {
    "professional": "Write in a polished, professional business tone.",
    "friendly": "Write in a warm, friendly, conversational tone.",
    "concise": "Write as briefly as possible — short sentences, no filler.",
    "formal": "Write in a formal, respectful tone suitable for senior stakeholders.",
}


def _clean_points(points_text: str) -> list[str]:
    """Split pasted bullet points / free text into clean bullet strings."""
    points: list[str] = []
    for raw in points_text.strip().splitlines():
        line = raw.strip()
        if not line:
            continue
        line = re.sub(r"^[-*•\d.)\s]+", "", line).strip()
        if line:
            points.append(line)
    if not points and points_text.strip():
        points = [points_text.strip()]
    return points


def _bullet_to_sentence(point: str) -> str:
    """Turn a terse bullet into a full sentence (best effort)."""
    s = point.strip()
    if not s:
        return s
    if s[-1] not in ".!?":
        s += "."
    if s[0].islower():
        s = s[0].upper() + s[1:]
    return s


def _body_from_points(points: list[str], tone: str) -> str:
    """Offline draft body: one paragraph per point, tone-aware wording."""
    sentences = [_bullet_to_sentence(p) for p in points]
    if tone == "concise":
        return "\n".join(f"- {s}" for s in sentences)
    if tone == "formal":
        return " ".join(
            f"Please note that {s[0].lower() + s[1:]}" if not s.lower().startswith(("please", "i am", "we "))
            else s
            for s in sentences
        )
    return " ".join(sentences)


def _salutation(recipient: str) -> str:
    return f"Hi {recipient}," if recipient.strip() else "Hi there,"


def _signature(sender_name: str, tone: str) -> str:
    closing = _TONE_CLOSINGS.get(tone, "Best regards,")
    name = sender_name.strip() or "[Your Name]"
    return f"{closing}\n{name}"


# ---------------------------------------------------------------------------
# Feature 1 — draft an email from bullet points / purpose
# ---------------------------------------------------------------------------

def draft_email(
    purpose: str,
    points_text: str,
    tone: str = "professional",
    recipient: str = "",
    sender_name: str = "",
) -> str:
    """Draft a complete email from a purpose + bullet points."""
    tone = tone.lower() if tone.lower() in TONES else "professional"
    purpose = purpose.strip() or "Update"
    points = _clean_points(points_text)

    if llm_available():
        try:
            system = (
                "You are a helpful email-writing assistant. "
                f"{_TONE_INSTRUCTIONS[tone]} "
                "Write a complete email with a greeting, body and sign-off. "
                "Do not add a subject line."
            )
            user = (
                f"Purpose of the email: {purpose}\n"
                f"Recipient: {recipient or 'not specified'}\n"
                f"Sender: {sender_name or 'not specified'}\n"
                "Key points to cover:\n"
                + "\n".join(f"- {p}" for p in points)
            )
            return _llm_complete(system, user)
        except Exception:
            pass  # fall through to offline mode — demo must never crash

    opener = _TONE_OPENERS[tone]
    body = _body_from_points(points, tone) if points else (
        "I wanted to reach out regarding this."
    )
    parts = [_salutation(recipient)]
    if opener:
        parts.append(opener)
    if tone in ("professional", "friendly", "formal"):
        parts.append(
            f"I am writing to you regarding {purpose.lower().rstrip('.')}."
        )
    parts.append(body)
    parts.append(_signature(sender_name, tone))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Feature 2 — reply to a pasted email thread
# ---------------------------------------------------------------------------

def _last_message(thread: str) -> str:
    """Best-effort extraction of the most recent message in a thread."""
    text = thread.strip()
    # Split on common reply separators and take the first chunk.
    for sep in (
        r"\nOn .* wrote:\n", r"\n---+\s*Original Message\s*---+\n",
        r"\nFrom: .*\nSent: .*\n", r"\n> ",
    ):
        chunks = re.split(sep, text, maxsplit=1)
        if len(chunks) > 1:
            text = chunks[0].strip()
            break
    return text


def _extract_questions(text: str) -> list[str]:
    questions = []
    for s in re.findall(r"[^.?!]*\?+", text):
        q = re.sub(r"\s+", " ", s).strip()
        if q:
            questions.append(q)
    return questions


def reply_to_email(
    thread: str,
    instructions: str = "",
    tone: str = "professional",
    sender_name: str = "",
) -> str:
    """Draft a reply to a pasted email thread."""
    tone = tone.lower() if tone.lower() in TONES else "professional"
    thread = thread.strip()
    if not thread:
        return "Please paste an email thread first."

    if llm_available():
        try:
            system = (
                "You are a helpful email assistant. Draft a reply to the "
                "email thread below. Answer every question it asks. "
                f"{_TONE_INSTRUCTIONS[tone]} "
                "Return only the reply email, no commentary."
            )
            user = f"Email thread:\n{thread}\n\n"
            if instructions.strip():
                user += f"Reply instructions: {instructions.strip()}\n"
            return _llm_complete(system, user)
        except Exception:
            pass

    latest = _last_message(thread)
    questions = _extract_questions(latest)
    opener = _TONE_OPENERS[tone]
    parts = ["Hi there,"]
    if opener:
        parts.append(opener)
    parts.append("Thank you for your email.")
    if questions:
        answers = []
        for q in questions:
            answers.append(
                f"Regarding your question — \"{q.rstrip('?')}?\" — "
                "I will confirm the details and get back to you shortly."
            )
        parts.append(" ".join(answers))
    else:
        parts.append(
            "I have noted the points you raised and will follow up "
            "with an update shortly."
        )
    if instructions.strip():
        parts.append(_bullet_to_sentence(instructions.strip()))
    parts.append(_signature(sender_name, tone))
    return "\n\n".join(parts)


# ---------------------------------------------------------------------------
# Feature 3 — summarise a long email
# ---------------------------------------------------------------------------

_STOPWORDS = set(
    "a an the and or but if then else for to of in on at by with from as is are "
    "was were be been being it its this that these those i you he she we they "
    "me him her us them my your his our their not no do does did have has had "
    "will would can could should may might please just also very really".split()
)


def _sentences(text: str) -> list[str]:
    text = re.sub(r"\s+", " ", text.strip())
    return [s.strip() for s in re.split(r"(?<=[.!?])\s+", text) if s.strip()]


def _score_sentence(sentence: str, word_freq: dict[str, int]) -> float:
    words = re.findall(r"[a-z]+", sentence.lower())
    if not words:
        return 0.0
    content = [w for w in words if w not in _STOPWORDS]
    if not content:
        return 0.0
    return sum(word_freq.get(w, 0) for w in content) / len(content)


def _strip_headers(text: str) -> str:
    """Drop common email header lines (From:/To:/Date:/Subject:/Cc:) so the
    summariser scores body sentences, not the header block."""
    lines = [
        ln for ln in text.splitlines()
        if not re.match(r"^\s*(From|To|Cc|Bcc|Date|Subject):", ln)
    ]
    return "\n".join(lines)


def summarise_email(text: str, max_sentences: int = 3) -> str:
    """Extractive summary: top-scoring sentences, kept in original order."""
    text = text.strip()
    if not text:
        return "Please paste an email to summarise."
    sentences = _sentences(_strip_headers(text))
    if len(sentences) <= max_sentences:
        return text

    if llm_available():
        try:
            system = (
                "Summarise the email below in 2-4 short bullet points. "
                "Keep names, dates, numbers and action items. "
                "Return only the summary."
            )
            return _llm_complete(system, text)
        except Exception:
            pass

    freq: dict[str, int] = {}
    for s in sentences:
        for w in re.findall(r"[a-z]+", s.lower()):
            if w not in _STOPWORDS:
                freq[w] = freq.get(w, 0) + 1
    scored = sorted(
        enumerate(sentences),
        key=lambda pair: _score_sentence(pair[1], freq),
        reverse=True,
    )
    top = sorted(idx for idx, _ in scored[:max_sentences])
    bullets = [f"- {sentences[i]}" for i in top]
    return "\n".join(bullets)


# ---------------------------------------------------------------------------
# Feature 5 — subject-line suggestions
# ---------------------------------------------------------------------------

_SUBJECT_TEMPLATES = {
    "professional": [
        "{topic}: update and next steps",
        "Regarding {topic}",
        "Action required: {topic}",
    ],
    "friendly": [
        "Quick note on {topic} 😊",
        "Let's talk about {topic}",
        "{topic} — a quick update",
    ],
    "concise": [
        "{topic}",
        "{topic}: update",
        "FYI: {topic}",
    ],
    "formal": [
        "Request concerning {topic}",
        "Formal update: {topic}",
        "Regarding the matter of {topic}",
    ],
}


def suggest_subjects(purpose: str, tone: str = "professional", count: int = 3) -> list[str]:
    """Subject-line suggestions for a given purpose and tone."""
    tone = tone.lower() if tone.lower() in TONES else "professional"
    topic = (purpose.strip() or "your email").rstrip(".")
    # Keep subjects short: use at most the first 6 words of a long purpose.
    words = topic.split()
    if len(words) > 6:
        topic = " ".join(words[:6])
        # Don't leave a dangling preposition/article at the end.
        while topic.split() and topic.split()[-1].lower() in {
            "the", "a", "an", "on", "of", "to", "for", "and", "in",
        }:
            topic = " ".join(topic.split()[:-1])
    topic = topic[:60]
    if len(topic) > 3 and topic[0].islower():
        topic = topic[0].upper() + topic[1:]

    if llm_available():
        try:
            system = (
                "Suggest short, clear email subject lines. "
                f"Tone: {tone}. Return one subject line per line, no numbering."
            )
            out = _llm_complete(system, f"Email purpose: {topic}\nGive {count} options.")
            lines = [l.strip(" -•1234567890. ") for l in out.splitlines() if l.strip()]
            if lines:
                return lines[:count]
        except Exception:
            pass

    templates = _SUBJECT_TEMPLATES[tone]
    return [t.format(topic=topic) for t in templates[:count]]


# ---------------------------------------------------------------------------
# Small demo helper
# ---------------------------------------------------------------------------

@dataclass
class DemoResult:
    draft: str
    reply: str
    summary: str
    subjects: list[str]
