"""AI-powered email analysis and response drafting using Claude."""

from __future__ import annotations

from dataclasses import dataclass

import anthropic

from .config import Config
from .email_client import Email


@dataclass
class EmailAnalysis:
    needs_response: bool
    urgency: str          # "high" | "medium" | "low"
    summary: str
    suggested_response: str | None
    action_items: list[str]
    note_content: str     # markdown note for Obsidian


_SYSTEM_PROMPT = """\
You are an intelligent email assistant. Analyze emails and provide structured JSON output.

For each email you will:
1. Determine if it needs a response from the recipient
2. Rate urgency (high/medium/low)
3. Write a concise 1-2 sentence summary
4. Draft a professional, concise reply if needed (null otherwise)
5. Extract action items as a list of short tasks
6. Write a markdown note suitable for an Obsidian vault

Always respond with valid JSON matching this exact schema:
{
  "needs_response": boolean,
  "urgency": "high" | "medium" | "low",
  "summary": "string",
  "suggested_response": "string or null",
  "action_items": ["string", ...],
  "note_content": "markdown string"
}

Guidelines:
- Newsletters, notifications, and receipts generally don't need responses.
- Questions, meeting requests, and personal messages usually do.
- Keep suggested_response professional but human-sounding.
- note_content should be a self-contained markdown note with a ## Summary section,
  ## Key Points bullets, and ## Action Items checklist.
"""


class AIProcessor:
    def __init__(self):
        self._client = anthropic.Anthropic(api_key=Config.ANTHROPIC_API_KEY)

    def analyze(self, em: Email) -> EmailAnalysis:
        """Analyze an email and return structured results."""
        user_message = f"""
From: {em.sender} <{em.sender_email}>
Date: {em.date.strftime('%Y-%m-%d %H:%M')}
Subject: {em.subject}

--- Email body ---
{em.body[:4000]}
"""
        response = self._client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=1024,
            system=_SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )

        import json
        raw = response.content[0].text.strip()
        # Strip markdown code fences if present
        if raw.startswith("```"):
            raw = raw.split("```")[1]
            if raw.startswith("json"):
                raw = raw[4:]
        data = json.loads(raw)

        return EmailAnalysis(
            needs_response=bool(data.get("needs_response", False)),
            urgency=data.get("urgency", "low"),
            summary=data.get("summary", ""),
            suggested_response=data.get("suggested_response"),
            action_items=data.get("action_items", []),
            note_content=data.get("note_content", ""),
        )

    def refine_response(self, em: Email, draft: str, instruction: str) -> str:
        """Refine a draft response with additional instructions."""
        messages = [
            {
                "role": "user",
                "content": (
                    f"Original email from {em.sender}:\n{em.body[:2000]}\n\n"
                    f"Current draft reply:\n{draft}\n\n"
                    f"Please refine the reply with this instruction: {instruction}\n"
                    f"Return only the revised reply text, nothing else."
                ),
            }
        ]
        response = self._client.messages.create(
            model="claude-sonnet-4-6",
            max_tokens=512,
            messages=messages,
        )
        return response.content[0].text.strip()
