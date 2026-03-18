"""Load and validate configuration from .env / environment."""

import os
from pathlib import Path
from dotenv import load_dotenv

# Load .env from repo root (one level up from src/)
_ROOT = Path(__file__).parent.parent
load_dotenv(_ROOT / ".env")


def _require(key: str) -> str:
    val = os.getenv(key)
    if not val:
        raise EnvironmentError(
            f"Required environment variable '{key}' is not set.\n"
            f"Copy .env.example to .env and fill in your values."
        )
    return val


class Config:
    # Email
    IMAP_HOST: str = os.getenv("IMAP_HOST", "imap.gmail.com")
    IMAP_PORT: int = int(os.getenv("IMAP_PORT", "993"))
    EMAIL_ADDRESS: str = os.getenv("EMAIL_ADDRESS", "")
    EMAIL_PASSWORD: str = os.getenv("EMAIL_PASSWORD", "")

    # AI
    ANTHROPIC_API_KEY: str = os.getenv("ANTHROPIC_API_KEY", "")

    # Obsidian
    OBSIDIAN_VAULT_PATH: str = os.getenv("OBSIDIAN_VAULT_PATH", "")
    OBSIDIAN_EMAILS_FOLDER: str = os.getenv("OBSIDIAN_EMAILS_FOLDER", "Emails")
    OBSIDIAN_TODOS_FILE: str = os.getenv("OBSIDIAN_TODOS_FILE", "Tasks/inbox.md")

    @classmethod
    def validate(cls) -> list[str]:
        """Return a list of missing required config keys."""
        missing = []
        for key in ("EMAIL_ADDRESS", "EMAIL_PASSWORD", "ANTHROPIC_API_KEY", "OBSIDIAN_VAULT_PATH"):
            if not getattr(cls, key):
                missing.append(key)
        return missing
