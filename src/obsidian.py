"""Write notes and todos directly into an Obsidian vault (filesystem-based)."""

from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

from .config import Config
from .email_client import Email
from .ai_processor import EmailAnalysis


def _vault() -> Path:
    p = Path(Config.OBSIDIAN_VAULT_PATH)
    if not p.exists():
        raise FileNotFoundError(
            f"Obsidian vault not found at: {p}\n"
            "Set OBSIDIAN_VAULT_PATH in your .env file."
        )
    return p


def _safe_filename(text: str, max_len: int = 60) -> str:
    """Convert text to a safe filename."""
    safe = re.sub(r'[\\/*?:"<>|]', "", text)
    safe = safe.strip().replace(" ", "-")
    return safe[:max_len]


def save_email_note(em: Email, analysis: EmailAnalysis) -> Path:
    """Save a full email note to the Obsidian vault. Returns the note path."""
    vault = _vault()
    folder = vault / Config.OBSIDIAN_EMAILS_FOLDER
    folder.mkdir(parents=True, exist_ok=True)

    date_str = em.date.strftime("%Y-%m-%d")
    filename = f"{date_str}-{_safe_filename(em.subject)}.md"
    note_path = folder / filename

    urgency_emoji = {"high": "🔴", "medium": "🟡", "low": "🟢"}.get(analysis.urgency, "⚪")

    content = f"""---
date: {date_str}
from: "{em.sender} <{em.sender_email}>"
subject: "{em.subject}"
urgency: {analysis.urgency}
needs_response: {str(analysis.needs_response).lower()}
tags: [email]
---

# {em.subject}

{urgency_emoji} **Urgency:** {analysis.urgency.capitalize()}
**From:** {em.sender} <{em.sender_email}>
**Date:** {em.date.strftime('%Y-%m-%d %H:%M')}
**Needs Response:** {"Yes" if analysis.needs_response else "No"}

{analysis.note_content}

---

## Original Email

> {em.body.replace(chr(10), chr(10) + '> ')}

"""

    if analysis.suggested_response:
        content += f"""
---

## Suggested Reply

{analysis.suggested_response}
"""

    note_path.write_text(content, encoding="utf-8")
    return note_path


def append_todos(action_items: list[str], source_subject: str) -> Path:
    """Append action items as checkboxes to the Obsidian todos file."""
    if not action_items:
        return Path(Config.OBSIDIAN_VAULT_PATH) / Config.OBSIDIAN_TODOS_FILE

    vault = _vault()
    todos_path = vault / Config.OBSIDIAN_TODOS_FILE
    todos_path.parent.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d %H:%M")
    block = f"\n### From: {source_subject} ({date_str})\n"
    for item in action_items:
        block += f"- [ ] {item}\n"
    block += "\n"

    if todos_path.exists():
        existing = todos_path.read_text(encoding="utf-8")
        todos_path.write_text(existing + block, encoding="utf-8")
    else:
        todos_path.write_text(f"# Email Action Items\n{block}", encoding="utf-8")

    return todos_path
