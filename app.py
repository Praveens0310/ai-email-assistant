"""
app.py — AI Email Assistant (Streamlit).

Draft, reply and summarise emails with tone control.

Runs in two modes, shown in the sidebar:
* LLM (OpenAI) — when OPENAI_API_KEY is set (see .env.example).
* Offline (template-based) — no key needed; drafting uses templates and
  summarisation is extractive. The app never crashes without a key.

The optional Gmail module (gmail_client.py) is NOT needed to run this app.
"""

import streamlit as st

from email_assistant import (
    TONES,
    active_mode,
    draft_email,
    reply_to_email,
    summarise_email,
    suggest_subjects,
)

st.set_page_config(page_title="AI Email Assistant", page_icon="✉️", layout="centered")

st.title("✉️ AI Email Assistant")
st.write(
    "Draft emails from bullet points, reply to threads, summarise long "
    "emails, and get subject lines — with tone control."
)

# --- Sidebar: mode + shared settings ---------------------------------------
mode = active_mode()
st.sidebar.header("Settings")
st.sidebar.info(f"**Mode:** {mode}")
if mode.startswith("Offline"):
    st.sidebar.caption(
        "No OpenAI key detected, so drafting uses built-in templates and "
        "summaries are extractive. Add `OPENAI_API_KEY` to a `.env` file "
        "for LLM-powered output."
    )
else:
    st.sidebar.caption("Using OpenAI via langchain-openai.")

tone = st.sidebar.selectbox(
    "Tone",
    options=list(TONES),
    format_func=lambda t: t.capitalize(),
    help="Applies to drafts and replies.",
)
sender_name = st.sidebar.text_input("Your name (for sign-off)", value="")
st.sidebar.markdown("---")
st.sidebar.caption(
    "Privacy: pasted emails are processed in memory only and are never "
    "stored. The optional Gmail module is read-only and not required."
)

# --- Tabs -------------------------------------------------------------------
tab_draft, tab_reply, tab_summarise = st.tabs(
    ["✍️ Draft", "↩️ Reply", "📄 Summarise"]
)

# --- Tab 1: Draft -----------------------------------------------------------
with tab_draft:
    st.subheader("Draft an email from bullet points")
    purpose = st.text_input(
        "Purpose / topic",
        placeholder="e.g. Requesting a one-week extension on the project deadline",
    )
    recipient = st.text_input("Recipient name (optional)", placeholder="e.g. Priya Sharma")
    points = st.text_area(
        "Key points (one per line)",
        height=140,
        placeholder=(
            "- Current deadline is 10 December\n"
            "- Need one extra week for testing\n"
            "- Will share daily progress updates"
        ),
    )
    if st.button("Generate draft", key="draft_btn"):
        if not points.strip():
            st.warning("Add at least one key point.")
        else:
            draft = draft_email(
                purpose=purpose,
                points_text=points,
                tone=tone,
                recipient=recipient,
                sender_name=sender_name,
            )
            st.text_area("Draft", value=draft, height=260)
            st.download_button(
                "Download draft (.txt)",
                data=draft,
                file_name="email_draft.txt",
                mime="text/plain",
            )
            st.subheader("Subject-line suggestions")
            for subject in suggest_subjects(purpose, tone=tone):
                st.write(f"• {subject}")

# --- Tab 2: Reply -----------------------------------------------------------
with tab_reply:
    st.subheader("Reply to an email thread")
    thread = st.text_area(
        "Paste the email thread",
        height=180,
        placeholder="Paste the email you received here...",
    )
    instructions = st.text_input(
        "Reply instructions (optional)",
        placeholder="e.g. Confirm the meeting on Friday and ask for the agenda",
    )
    if st.button("Generate reply", key="reply_btn"):
        if not thread.strip():
            st.warning("Paste an email thread first.")
        else:
            reply = reply_to_email(
                thread=thread,
                instructions=instructions,
                tone=tone,
                sender_name=sender_name,
            )
            st.text_area("Reply", value=reply, height=260)
            st.download_button(
                "Download reply (.txt)",
                data=reply,
                file_name="email_reply.txt",
                mime="text/plain",
            )

# --- Tab 3: Summarise -------------------------------------------------------
with tab_summarise:
    st.subheader("Summarise a long email")
    long_email = st.text_area(
        "Paste the long email",
        height=180,
        placeholder="Paste a long email here to get a short summary...",
    )
    max_sentences = st.slider("Summary length (sentences)", 2, 5, 3)
    if st.button("Summarise", key="summary_btn"):
        if not long_email.strip():
            st.warning("Paste an email first.")
        else:
            summary = summarise_email(long_email, max_sentences=max_sentences)
            st.markdown(summary)

st.markdown("---")
st.caption(
    "AI Email Assistant — draft, reply and summarise with tone control. "
    "Inspired by tutorial: https://youtu.be/F4HquZdgKk4"
)
