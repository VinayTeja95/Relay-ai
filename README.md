# Relay

**A local follow-up agent that finds the commitments in a message, shows the words it relied on, and waits for your approval.**

Promises get made in emails, chats and meeting notes, then lost. Paste one in and Relay suggests who owes what, and by when. Nothing becomes a task until you approve it, and Relay cannot send anything.

It is a single-user portfolio project that runs on your computer. It is not production software.

| Mode | What produces the suggestions | Status |
|---|---|---|
| **Mock** (default) | Hand-written answers for nine built-in sample messages. Offline, free, not AI | Working and tested |
| **Claude** | Claude Agent SDK with read-only MCP tools | Code complete, tested against a local stand-in. **Live inference needs an API key and has not been tested** |

![Attention view with overdue, due today, review and waiting counts](docs/screenshots/attention.png)

## Features

- **Capture:** paste an email, chat message or meeting note with its date and timezone.
- **Extract:** suggestions with owner, deadline, next step and the exact supporting quote, highlighted in the message.
- **Review:** edit, approve or dismiss. Approving without an owner or date asks first. Double clicks make one task.
- **Track:** today, upcoming, waiting, overdue and completed views, with title search.
- **Remind:** in-app reminders with snooze, plus a demo clock to show them without waiting.
- **Follow up:** generate a draft, edit it, copy it. You send it yourself.
- **Ask:** read-only questions about your tasks (mock mode gives a fixed summary).
- **Account for it:** activity log with retry, call limits and usage for Claude mode, one-click erase.

| Inbox: evidence highlighted in the source | Task: reminder, evidence and draft |
|---|---|
| ![Inbox with a meeting note and a suggestion to review](docs/screenshots/inbox.png) | ![Task detail with a follow-up draft](docs/screenshots/task.png) |

<img src="docs/screenshots/mobile.png" alt="Attention view on a phone-sized screen" width="260">

All data in the screenshots is made up.

## Technology

| Layer | Used |
|---|---|
| API | Python 3.15, FastAPI, Pydantic |
| Storage | SQLite through the standard `sqlite3` module |
| AI | Claude Agent SDK (`claude-agent-sdk` 0.2.205), in-process MCP server |
| UI | React 19, TypeScript, Vite, plain CSS |
| Tests | pytest, Vitest, Testing Library |

[PROJECT_HANDOVER.md](PROJECT_HANDOVER.md) explains the design in depth.

## Run it

You need Python 3.15 and Node 26 (the tested versions).

First-time setup, from the project folder:

```sh
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.lock
npm --prefix frontend ci
```

Then use two terminals:

```sh
# Terminal 1: API on http://127.0.0.1:8000 (interactive docs at /docs)
cd backend && .venv/bin/uvicorn app.main:create_app --factory --port 8000 --reload --reload-dir app

# Terminal 2: app on http://127.0.0.1:5173
npm --prefix frontend run dev
```

If `node` is not installed but this folder contains `.tools/node`, run `export PATH="$PWD/.tools/node/bin:$PATH"` in the project folder first.

Follow [docs/demo-script.md](docs/demo-script.md) for a 90-second demo.

## Use Claude (optional, costs money)

1. `cp .env.example .env`
2. In `.env` set `RELAY_PROVIDER=claude` and `ANTHROPIC_API_KEY=` to a **personal** key from the [Claude Console](https://platform.claude.com). Never an employer's key.
3. Restart the API. Settings shows the model and usage.

Use made-up messages. What you analyze, draft from or ask about is sent to Anthropic. The SDK also adds your operating system, a temporary folder path, the date and the budget to each request.

| Setting | Default | Note |
|---|---|---|
| `RELAY_MODEL` | `claude-opus-5-6` | $4 / $20 per million tokens in / out; requires 30-day data retention. `claude-haiku-5-5` is far cheaper ($0.10 / $0.50) but has not been tried here |
| `RELAY_MAX_BUDGET_USD` | 0.10 per request | Checked by the SDK between turns, so one turn can overshoot |
| `RELAY_DAILY_CALL_LIMIT` | 20 | Resets at UTC midnight; erasing data does not reset it |

Each request is also limited to 4,000 output tokens per turn, 60 seconds, 3 turns (extract, draft) or 6 (questions) and 8 tool calls. Also set a spending limit in the Console: it is the only hard one.

### What Claude can and cannot do

| Request | Tools it gets |
|---|---|
| Analyze a message, write a draft | None, beyond returning the structured answer |
| Ask about your tasks | `list_pending_tasks`, `list_overdue_tasks`, `get_task_details`, `get_source_message` |

All four only read, through a read-only database connection. There are no built-in tools (no shell, files or web), no other MCP servers and no loaded settings or skills. A hook checks every tool call and refuses anything else. Changing data always takes your click in the app: approve, edit, complete or erase.

The key is read only from `.env`. Keys and logins already in your shell are blanked for the SDK's subprocess, which gets an empty config folder.

## Test it

```sh
cd backend && .venv/bin/pytest -q
npm --prefix frontend test
npm --prefix frontend run build   # type-checks too
```

Results on 26 December 2026 (macOS, Python 3.15.1, Node 26.15.1):

| Suite | Result |
|---|---|
| Backend (`pytest`) | 114 passed, 13 of them through the real Agent SDK against a stand-in |
| Frontend (`vitest`) | 9 passed |
| Type-check and production build | Succeeded |
| Backend coverage (`coverage.py`, branch mode) | 97% |
| Frontend coverage (Vitest, V8) | 32% of lines. Most pages have no automated test |

Coverage was measured with temporary installs that are not project dependencies. The full workflow was also checked in headless Chrome with a one-off script that is not in this repository.

Tests use temporary databases and a controlled clock. `tests/test_claude_agent.py` runs the real Agent SDK against `tests/fake_anthropic.py`, a local stand-in, so no test needs a key, costs anything or leaves your computer.

## How it works

```mermaid
flowchart TD
    A[Paste a message] --> B[FastAPI validates and saves it]
    B --> C[Mock or Claude suggests actions]
    C --> D{Valid shape, and quote found word for word?}
    D -->|No| E[Rejected, with a visible reason]
    D -->|Yes| F[Pending suggestion]
    F -->|Dismiss| G[Logged]
    F -->|Approve| H[One transaction: task + status + log entry]
    H --> I[Attention view and reminders]
    H --> J[Draft to edit and copy]
    K[Ask about tasks] --> L[Claude or mock]
    L -->|read only| M[In-process MCP tools]
```

In development the browser talks to Vite, which forwards `/api` to FastAPI. All data stays in one SQLite file.

| Where | What |
|---|---|
| `backend/app/routes/` | Thin HTTP handlers |
| `backend/app/services/` | The rules: extraction checks, approval, deadlines, reminders, drafts |
| `backend/app/providers/` | `fake.py` (mock) and `claude_agent.py`. They return data and cannot change the database |
| `backend/app/mcp_tools.py` | The four read-only tools and the in-process MCP server |
| `backend/app/services/usage.py` | Daily limit and usage records |
| `backend/app/db.py`, `repositories.py` | Schema migrations, transactions, SQL |
| `frontend/src/` | React pages and components, plain CSS |

Decisions worth knowing:

- **Suggestions are untrusted.** Output must match a strict schema, and its quote must appear in the message exactly. Otherwise it is rejected.
- **One approval, one task.** The check and the writes share a `BEGIN IMMEDIATE` transaction, and `tasks.proposal_id` is `UNIQUE` as a backstop.
- **Deadlines keep their meaning.** "By Wednesday" is stored as a date with no invented time, and is overdue only after that day ends in the task's timezone. Timed deadlines are stored in UTC.
- **Reminders are calculated when read.** No background job exists, so nothing appears while the app is closed.
- **Relay cannot send anything.** There is no email, calendar or messaging code.

## Limitations

- Mock mode cannot read your own text. It says so and keeps the message.
- Claude mode has never run against the real API, so its extraction and draft quality are unmeasured.
- The SDK bundles a large Claude Code program and starts it for each request, which adds a delay.
- A question has no memory of earlier questions.
- There is no login. The API is meant for `127.0.0.1` only and refuses other hosts and web origins. Do not deploy it.
- A quote check proves the words are real, not that the suggestion interprets them correctly. That is what review is for.
- Two different tasks taken from the *same* quote, with the same owner and next step, count as duplicates.
- Messages and tasks are not encrypted. They sit in `backend/data/relay.db`, which git ignores.
- A dismissed suggestion cannot be restored.
