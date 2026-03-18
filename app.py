#!/usr/bin/env python3
"""
Email → Obsidian Terminal App
Checks your inbox, uses Claude to analyse emails, drafts replies,
and saves notes + todos straight into your Obsidian vault.

Usage:
    python app.py
    python app.py --unread          # only show unread emails
    python app.py --limit 30        # fetch up to 30 emails
    python app.py --folder INBOX    # choose folder
"""

from __future__ import annotations

import argparse
import sys
import textwrap
from pathlib import Path
from typing import Optional

from rich import box
from rich.columns import Columns
from rich.console import Console
from rich.markdown import Markdown
from rich.panel import Panel
from rich.prompt import Confirm, Prompt
from rich.rule import Rule
from rich.table import Table
from rich.text import Text

# ── project imports ──────────────────────────────────────────────────────────
sys.path.insert(0, str(Path(__file__).parent))
from src.config import Config
from src.email_client import Email, EmailClient
from src.ai_processor import AIProcessor, EmailAnalysis
from src import obsidian

console = Console()

URGENCY_COLOR = {"high": "red", "medium": "yellow", "low": "green"}
URGENCY_ICON = {"high": "●", "medium": "●", "low": "●"}


# ── helpers ───────────────────────────────────────────────────────────────────

def _check_config() -> bool:
    missing = Config.validate()
    if missing:
        console.print(
            Panel(
                f"[bold red]Missing configuration:[/bold red]\n\n"
                + "\n".join(f"  • [yellow]{k}[/yellow]" for k in missing)
                + "\n\nCopy [cyan].env.example[/cyan] to [cyan].env[/cyan] and fill in the values.",
                title="[red]Setup Required[/red]",
                border_style="red",
            )
        )
        return False
    return True


def _email_table(emails: list[Email]) -> Table:
    table = Table(
        show_header=True,
        header_style="bold magenta",
        box=box.ROUNDED,
        expand=True,
        show_lines=False,
    )
    table.add_column("#", style="dim", width=4, justify="right")
    table.add_column("●", width=3, justify="center")
    table.add_column("From", style="cyan", max_width=28)
    table.add_column("Subject", style="bold white", ratio=3)
    table.add_column("Date", style="dim", width=12, justify="right")

    for i, em in enumerate(emails, 1):
        read_mark = " " if em.is_read else "[bold cyan]●[/bold cyan]"
        date_str = em.date.strftime("%b %d %H:%M")
        table.add_row(
            str(i),
            read_mark,
            em.sender[:26],
            em.subject[:60],
            date_str,
        )

    return table


def _analysis_panel(em: Email, analysis: EmailAnalysis) -> Panel:
    color = URGENCY_COLOR.get(analysis.urgency, "white")
    icon = URGENCY_ICON.get(analysis.urgency, "●")

    lines: list[str] = []
    lines.append(
        f"[{color}]{icon} Urgency: {analysis.urgency.upper()}[/{color}]"
        + ("  [bold green]⟵ NEEDS REPLY[/bold green]" if analysis.needs_response else "")
    )
    lines.append("")
    lines.append(f"[bold]Summary:[/bold] {analysis.summary}")

    if analysis.action_items:
        lines.append("")
        lines.append("[bold]Action items:[/bold]")
        for item in analysis.action_items:
            lines.append(f"  [yellow]•[/yellow] {item}")

    return Panel(
        "\n".join(lines),
        title=f"[bold]AI Analysis[/bold] — {em.subject[:50]}",
        border_style=color,
        padding=(1, 2),
    )


def _show_email(em: Email) -> None:
    console.print(Rule(f"[bold cyan]{em.subject}[/bold cyan]"))
    meta = Table.grid(padding=(0, 1))
    meta.add_column(style="dim")
    meta.add_column()
    meta.add_row("From:", f"[cyan]{em.sender}[/cyan] <{em.sender_email}>")
    meta.add_row("Date:", em.date.strftime("%Y-%m-%d %H:%M"))
    console.print(meta)
    console.print()

    body_preview = em.body[:2000] + ("…" if len(em.body) > 2000 else "")
    console.print(
        Panel(body_preview, title="Body", border_style="dim", padding=(1, 2))
    )


def _show_draft(draft: str) -> None:
    console.print(
        Panel(
            Markdown(draft),
            title="[bold green]Suggested Reply[/bold green]",
            border_style="green",
            padding=(1, 2),
        )
    )


# ── main interactive loop ─────────────────────────────────────────────────────

def process_email(
    em: Email,
    ai: AIProcessor,
    analysis: Optional[EmailAnalysis] = None,
) -> None:
    """Interactive processing for a single email."""
    _show_email(em)
    console.print()

    if analysis is None:
        with console.status("[bold yellow]Analysing with Claude…"):
            analysis = ai.analyze(em)

    console.print(_analysis_panel(em, analysis))
    console.print()

    # ── Menu ──────────────────────────────────────────────────────────────────
    options: list[tuple[str, str]] = [("s", "Save note to Obsidian")]
    if analysis.action_items:
        options.append(("t", "Save todos to Obsidian"))
    if analysis.suggested_response:
        options.append(("r", "View / edit suggested reply"))
    options.append(("b", "Back to inbox"))
    options.append(("q", "Quit"))

    while True:
        console.print("[dim]" + "  ".join(f"[{k}] {v}" for k, v in options) + "[/dim]")
        choice = Prompt.ask("Action", default="b").strip().lower()

        if choice == "s":
            with console.status("[bold yellow]Saving note…"):
                path = obsidian.save_email_note(em, analysis)
            console.print(f"[green]✓ Note saved:[/green] {path}")

        elif choice == "t" and analysis.action_items:
            with console.status("[bold yellow]Saving todos…"):
                path = obsidian.append_todos(analysis.action_items, em.subject)
            console.print(f"[green]✓ Todos appended:[/green] {path}")

        elif choice == "r" and analysis.suggested_response:
            _show_draft(analysis.suggested_response)
            while True:
                sub = Prompt.ask(
                    "[dim][[c]opy to clipboard  [e]dit  [b]ack][/dim] Action",
                    default="b",
                ).strip().lower()
                if sub == "e":
                    instruction = Prompt.ask("Refinement instruction")
                    with console.status("[bold yellow]Refining with Claude…"):
                        analysis.suggested_response = ai.refine_response(
                            em, analysis.suggested_response, instruction
                        )
                    _show_draft(analysis.suggested_response)
                elif sub == "c":
                    try:
                        import subprocess
                        subprocess.run(
                            ["xclip", "-selection", "clipboard"],
                            input=analysis.suggested_response.encode(),
                            check=True,
                        )
                        console.print("[green]✓ Copied to clipboard[/green]")
                    except Exception:
                        try:
                            subprocess.run(
                                ["xsel", "--clipboard", "--input"],
                                input=analysis.suggested_response.encode(),
                                check=True,
                            )
                            console.print("[green]✓ Copied to clipboard[/green]")
                        except Exception:
                            console.print(
                                "[yellow]Could not copy — paste manually:[/yellow]\n"
                                + analysis.suggested_response
                            )
                    break
                else:
                    break

        elif choice == "b":
            return

        elif choice == "q":
            console.print("[dim]Goodbye.[/dim]")
            sys.exit(0)

        console.print()


def run(limit: int, unread_only: bool, folder: str, auto_analyse: bool) -> None:
    console.print(
        Panel(
            "[bold cyan]Email → Obsidian[/bold cyan]\n"
            "[dim]Powered by Claude AI[/dim]",
            border_style="cyan",
            padding=(0, 4),
        )
    )

    if not _check_config():
        return

    ai = AIProcessor()

    # ── Fetch emails ──────────────────────────────────────────────────────────
    with console.status(f"[bold]Connecting to {Config.IMAP_HOST}…"):
        try:
            client = EmailClient()
            client.connect()
        except Exception as exc:
            console.print(f"[red]Connection failed:[/red] {exc}")
            return

    with console.status(f"[bold]Fetching emails from {folder}…"):
        try:
            emails = client.fetch_emails(folder=folder, limit=limit, unread_only=unread_only)
        except Exception as exc:
            console.print(f"[red]Fetch failed:[/red] {exc}")
            client.disconnect()
            return

    client.disconnect()

    if not emails:
        console.print("[dim]No emails found.[/dim]")
        return

    # ── Optionally bulk-analyse all emails upfront ────────────────────────────
    analyses: dict[int, EmailAnalysis] = {}
    if auto_analyse:
        with console.status(f"[bold yellow]Analysing {len(emails)} emails with Claude…"):
            for em in emails:
                try:
                    analyses[em.uid] = ai.analyze(em)
                except Exception as exc:
                    console.print(f"[red]Analysis failed for '{em.subject}':[/red] {exc}")

    # ── Inbox list loop ───────────────────────────────────────────────────────
    while True:
        console.print()
        console.print(Rule(f"[bold]Inbox[/bold] — {len(emails)} emails"))

        if auto_analyse and analyses:
            # Annotate table with urgency info
            table = Table(
                show_header=True,
                header_style="bold magenta",
                box=box.ROUNDED,
                expand=True,
            )
            table.add_column("#", style="dim", width=4, justify="right")
            table.add_column("●", width=3, justify="center")
            table.add_column("!", width=3, justify="center")
            table.add_column("R?", width=4, justify="center")
            table.add_column("From", style="cyan", max_width=26)
            table.add_column("Subject", style="bold white", ratio=3)
            table.add_column("Date", style="dim", width=12, justify="right")

            for i, em in enumerate(emails, 1):
                a = analyses.get(em.uid)
                read_mark = " " if em.is_read else "[bold cyan]●[/bold cyan]"
                urgency_cell = ""
                reply_cell = ""
                if a:
                    color = URGENCY_COLOR.get(a.urgency, "white")
                    urgency_cell = f"[{color}]●[/{color}]"
                    reply_cell = "[green]✓[/green]" if a.needs_response else "[dim]—[/dim]"
                date_str = em.date.strftime("%b %d %H:%M")
                table.add_row(
                    str(i), read_mark, urgency_cell, reply_cell,
                    em.sender[:24], em.subject[:58], date_str,
                )
            console.print(table)
        else:
            console.print(_email_table(emails))

        console.print()
        console.print("[dim][1-N] open email  [a] analyse all  [q] quit[/dim]")
        choice = Prompt.ask("Select", default="q").strip().lower()

        if choice == "q":
            console.print("[dim]Goodbye.[/dim]")
            break
        elif choice == "a" and not auto_analyse:
            auto_analyse = True
            with console.status(f"[bold yellow]Analysing {len(emails)} emails…"):
                for em in emails:
                    try:
                        analyses[em.uid] = ai.analyze(em)
                    except Exception as exc:
                        console.print(f"[red]Failed '{em.subject}':[/red] {exc}")
        elif choice.isdigit():
            idx = int(choice) - 1
            if 0 <= idx < len(emails):
                process_email(emails[idx], ai, analyses.get(emails[idx].uid))
            else:
                console.print(f"[red]Invalid selection. Enter 1–{len(emails)}.[/red]")
        else:
            console.print("[red]Unknown command.[/red]")


# ── CLI entry point ───────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="Check emails, draft replies, and save to Obsidian."
    )
    parser.add_argument(
        "--limit", type=int, default=20, help="Number of emails to fetch (default: 20)"
    )
    parser.add_argument(
        "--unread", action="store_true", help="Fetch unread emails only"
    )
    parser.add_argument(
        "--folder", default="INBOX", help="IMAP folder to read (default: INBOX)"
    )
    parser.add_argument(
        "--analyse-all", action="store_true",
        help="Pre-analyse all fetched emails with Claude on startup"
    )
    args = parser.parse_args()

    run(
        limit=args.limit,
        unread_only=args.unread,
        folder=args.folder,
        auto_analyse=args.analyse_all,
    )


if __name__ == "__main__":
    main()
