# Email → Obsidian Terminal App

A terminal app that connects to your email inbox, uses **Claude AI** to analyse
each email, drafts replies for ones that need a response, and saves notes and
todos directly into your **Obsidian vault**.

## Features

- Fetches emails via IMAP (Gmail, Outlook, Yahoo, etc.)
- Claude AI analyses every email:
  - Detects whether a reply is needed
  - Rates urgency (high / medium / low)
  - Summarises in 1–2 sentences
  - Extracts action items
  - Drafts a professional reply
  - Writes a markdown note for Obsidian
- Interactive TUI built with [Rich](https://github.com/Textualize/rich)
- Saves notes to `<vault>/<OBSIDIAN_EMAILS_FOLDER>/`
- Appends todos to `<vault>/<OBSIDIAN_TODOS_FILE>`
- Lets you refine the AI draft reply interactively

## Quick Start

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure

```bash
cp .env.example .env
# Edit .env with your credentials
```

| Variable | Description |
|---|---|
| `IMAP_HOST` | IMAP server (e.g. `imap.gmail.com`) |
| `IMAP_PORT` | Usually `993` for SSL |
| `EMAIL_ADDRESS` | Your email address |
| `EMAIL_PASSWORD` | App password (see below for Gmail) |
| `ANTHROPIC_API_KEY` | Get from [console.anthropic.com](https://console.anthropic.com) |
| `OBSIDIAN_VAULT_PATH` | Absolute path to your vault folder |
| `OBSIDIAN_EMAILS_FOLDER` | Subfolder for email notes (default: `Emails`) |
| `OBSIDIAN_TODOS_FILE` | Relative path to todos file (default: `Tasks/inbox.md`) |

#### Gmail App Password

1. Enable 2-Factor Authentication on your Google account
2. Go to [myaccount.google.com/apppasswords](https://myaccount.google.com/apppasswords)
3. Create a new App Password → copy it into `EMAIL_PASSWORD`

### 3. Run

```bash
python app.py                    # fetch last 20 emails
python app.py --unread           # unread only
python app.py --limit 50         # fetch more
python app.py --analyse-all      # pre-analyse all on startup
python app.py --folder "Sent"    # different IMAP folder
```

## Keyboard Shortcuts (in-app)

| Key | Action |
|---|---|
| `1`–`N` | Open email N |
| `a` | Analyse all emails with Claude |
| `s` | Save note to Obsidian |
| `t` | Save todos to Obsidian |
| `r` | View / refine suggested reply |
| `e` | Refine reply with an instruction |
| `c` | Copy reply to clipboard |
| `b` | Back |
| `q` | Quit |

## Project Structure

```
.
├── app.py              # Main TUI entry point
├── src/
│   ├── config.py       # .env loading & validation
│   ├── email_client.py # IMAP fetching & parsing
│   ├── ai_processor.py # Claude AI analysis & reply drafting
│   └── obsidian.py     # Write notes/todos to vault
├── requirements.txt
└── .env.example
```
