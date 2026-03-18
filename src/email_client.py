"""IMAP email fetching utilities."""

from __future__ import annotations

import email
import email.utils
from dataclasses import dataclass, field
from datetime import datetime
from email.header import decode_header, make_header
from typing import Generator

import imapclient

from .config import Config


@dataclass
class Email:
    uid: int
    subject: str
    sender: str
    sender_email: str
    date: datetime
    body: str
    is_read: bool
    message_id: str = ""
    reply_to: str = ""
    raw_headers: dict = field(default_factory=dict)

    def short_preview(self, chars: int = 120) -> str:
        return self.body[:chars].replace("\n", " ").strip() + ("…" if len(self.body) > chars else "")


def _decode_str(value: str | bytes | None) -> str:
    if value is None:
        return ""
    if isinstance(value, bytes):
        return str(make_header(decode_header(value.decode("utf-8", errors="replace"))))
    return str(make_header(decode_header(value)))


def _extract_body(msg: email.message.Message) -> str:
    """Extract plain-text body, falling back to HTML stripped of tags."""
    plain = ""
    html = ""
    if msg.is_multipart():
        for part in msg.walk():
            ctype = part.get_content_type()
            disp = str(part.get("Content-Disposition", ""))
            if "attachment" in disp:
                continue
            if ctype == "text/plain":
                plain += part.get_payload(decode=True).decode("utf-8", errors="replace")
            elif ctype == "text/html" and not plain:
                html += part.get_payload(decode=True).decode("utf-8", errors="replace")
    else:
        payload = msg.get_payload(decode=True)
        if payload:
            plain = payload.decode("utf-8", errors="replace")

    if plain:
        return plain.strip()
    # Very light HTML tag strip for fallback
    import re
    return re.sub(r"<[^>]+>", "", html).strip()


def _parse_message(uid: int, raw: bytes, flags: tuple) -> Email:
    msg = email.message_from_bytes(raw)
    subject = _decode_str(msg.get("Subject", "(no subject)"))
    from_raw = msg.get("From", "")
    parsed_from = email.utils.parseaddr(from_raw)
    sender_name = _decode_str(parsed_from[0]) or parsed_from[1]
    sender_email = parsed_from[1]

    date_str = msg.get("Date", "")
    try:
        date = email.utils.parsedate_to_datetime(date_str)
    except Exception:
        date = datetime.now()

    body = _extract_body(msg)
    is_read = b"\\Seen" in flags

    return Email(
        uid=uid,
        subject=subject,
        sender=sender_name,
        sender_email=sender_email,
        date=date,
        body=body,
        is_read=is_read,
        message_id=msg.get("Message-ID", ""),
        reply_to=msg.get("Reply-To", sender_email),
    )


class EmailClient:
    def __init__(self):
        self._client: imapclient.IMAPClient | None = None

    def connect(self) -> None:
        self._client = imapclient.IMAPClient(
            host=Config.IMAP_HOST,
            port=Config.IMAP_PORT,
            ssl=True,
        )
        self._client.login(Config.EMAIL_ADDRESS, Config.EMAIL_PASSWORD)

    def disconnect(self) -> None:
        if self._client:
            try:
                self._client.logout()
            except Exception:
                pass
            self._client = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        self.disconnect()

    def fetch_emails(
        self,
        folder: str = "INBOX",
        limit: int = 20,
        unread_only: bool = False,
    ) -> list[Email]:
        """Fetch the most recent `limit` emails from `folder`."""
        assert self._client, "Not connected"
        self._client.select_folder(folder, readonly=True)

        criteria = ["UNSEEN"] if unread_only else ["ALL"]
        uids = self._client.search(criteria)
        uids = sorted(uids)[-limit:]  # newest last

        if not uids:
            return []

        response = self._client.fetch(uids, ["RFC822", "FLAGS"])
        emails: list[Email] = []
        for uid, data in response.items():
            raw = data.get(b"RFC822", b"")
            flags = data.get(b"FLAGS", ())
            if raw:
                emails.append(_parse_message(uid, raw, flags))

        emails.sort(key=lambda e: e.date, reverse=True)
        return emails

    def mark_read(self, uid: int, folder: str = "INBOX") -> None:
        assert self._client, "Not connected"
        self._client.select_folder(folder)
        self._client.add_flags([uid], [imapclient.SEEN])
