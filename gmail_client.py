"""
gmail_client.py — OPTIONAL read-only Gmail module.

This module is NOT required to run the app. It is only used if you want to
pull your own recent emails into the assistant instead of pasting them.

Setup (only if you want Gmail reading):
    1. Create a Google Cloud project and enable the Gmail API.
    2. Create OAuth 2.0 desktop-app credentials and download them as
       ``credentials.json`` into this folder (never commit that file —
       it is covered by .gitignore).
    3. Install the Google client libraries:
           pip install google-api-python-client google-auth-oauthlib
    4. Run ``python gmail_client.py`` once to complete the OAuth flow;
       a ``token.json`` is created locally for reuse.

Scope is read-only (gmail.readonly). Nothing is sent, deleted or modified.
No credentials are hard-coded anywhere in this project.
"""

from __future__ import annotations

import os
from typing import Any

SCOPES = ["https://www.googleapis.com/auth/gmail.readonly"]
CREDENTIALS_FILE = os.path.join(os.path.dirname(__file__), "credentials.json")
TOKEN_FILE = os.path.join(os.path.dirname(__file__), "token.json")


def _service():
    """Build an authenticated Gmail service. Raises a clear error if the
    optional Google libraries or credentials are missing."""
    try:
        from google.auth.transport.requests import Request
        from google.oauth2.credentials import Credentials
        from google_auth_oauthlib.flow import InstalledAppFlow
        from googleapiclient.discovery import build
    except ImportError as exc:  # pragma: no cover
        raise RuntimeError(
            "Gmail support needs the Google client libraries: "
            "pip install google-api-python-client google-auth-oauthlib"
        ) from exc

    creds = None
    if os.path.exists(TOKEN_FILE):
        creds = Credentials.from_authorized_user_file(TOKEN_FILE, SCOPES)
    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            if not os.path.exists(CREDENTIALS_FILE):
                raise RuntimeError(
                    "credentials.json not found. Download OAuth desktop-app "
                    "credentials from Google Cloud Console and save them as "
                    "credentials.json next to this file."
                )
            flow = InstalledAppFlow.from_client_secrets_file(
                CREDENTIALS_FILE, SCOPES
            )
            creds = flow.run_local_server(port=0)
        with open(TOKEN_FILE, "w", encoding="utf-8") as fh:
            fh.write(creds.to_json())
    return build("gmail", "v1", credentials=creds)


def list_recent_emails(max_results: int = 5) -> list[dict[str, Any]]:
    """Return the most recent inbox messages (subject, sender, snippet).

    Read-only: only message metadata + snippet are fetched.
    """
    service = _service()
    response = (
        service.users()
        .messages()
        .list(userId="me", maxResults=max_results)
        .execute()
    )
    emails: list[dict[str, Any]] = []
    for msg in response.get("messages", []):
        detail = (
            service.users()
            .messages()
            .get(userId="me", id=msg["id"], format="metadata")
            .execute()
        )
        headers = {
            h["name"].lower(): h["value"]
            for h in detail.get("payload", {}).get("headers", [])
        }
        emails.append(
            {
                "id": msg["id"],
                "from": headers.get("from", ""),
                "subject": headers.get("subject", ""),
                "date": headers.get("date", ""),
                "snippet": detail.get("snippet", ""),
            }
        )
    return emails


if __name__ == "__main__":
    for email in list_recent_emails():
        print(f"{email['date']} | {email['from']} | {email['subject']}")
        print(f"  {email['snippet']}")
        print()
