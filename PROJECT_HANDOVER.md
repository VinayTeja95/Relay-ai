# Relay: technical handover

State as of 26 December 2026. Written for a reviewer who has only this repository.

Companion files: [README.md](README.md) (setup), [PROJECT_SPEC.md](PROJECT_SPEC.md) (requirements), [PROGRESS.md](PROGRESS.md) (status log), [docs/demo-script.md](docs/demo-script.md) (90-second demo).

## Contents

1. [Overview](#1-overview)
2. [Status at a glance](#2-status-at-a-glance)
3. [Features and user workflows](#3-features-and-user-workflows)
4. [Technology choices](#4-technology-choices)
5. [Architecture and data flow](#5-architecture-and-data-flow)
6. [Repository structure](#6-repository-structure)
7. [API](#7-api)
8. [Database](#8-database)
9. [Claude Agent SDK and orchestration](#9-claude-agent-sdk-and-orchestration)
10. [MCP server and tools](#10-mcp-server-and-tools)
11. [Security, permissions and human approval](#11-security-permissions-and-human-approval)
12. [Structured output and validation](#12-structured-output-and-validation)
13. [Mock and live providers](#13-mock-and-live-providers)
14. [Tests](#14-tests)
15. [Challenges and resolutions](#15-challenges-and-resolutions)
16. [Decisions and trade-offs](#16-decisions-and-trade-offs)
17. [Install, configure, run](#17-install-configure-run)
18. [Limitations and pending work](#18-limitations-and-pending-work)
19. [Roadmap](#19-roadmap)
20. [How it works, for beginners](#20-how-it-works-for-beginners)
21. [Interview questions](#21-interview-questions)
22. [Resume bullets](#22-resume-bullets)

## 1. Overview

**Problem.** Commitments are made in emails, chats and meetings. Remembering who promised what, when it is due and which reply still needs writing takes effort, and things slip.

**What Relay does.** You paste a message. Relay proposes commitments, each with an owner, a deadline or a request to clarify, a next step and the exact words it relied on. You review them. Approved ones become tasks with deadlines, reminders and editable follow-up drafts.

**Value proposition.** A small action list you can trust, because every item traces back to a quote and nothing happens without you.

**Scope.** A local, single-user portfolio project built with Claude Code as a coding assistant. It has no login, is not deployed and is not production software. It connects to no mail, calendar, chat or issue tracker. All sample data is invented.

## 2. Status at a glance

### What has been verified, and how

| Level | Meaning | What is in it |
|---|---|---|
| **Implemented and tested** | Runs for real, covered by automated tests or a browser run | Saving messages, review, approval, tasks, filters, reminders, drafts, activity, erase, demo clock, mock provider |
| **Tested against a stand-in** | The real Claude Agent SDK and its subprocess, with a local fake of the Claude API | Claude extraction, drafting, questions, MCP tool calls, permission hook, error handling, limits, usage records |
| **Live tested against Claude** | A real model answered | **Nothing.** No API key was available and no call to the Claude API has been made |
| **Planned** | Not built | See [Roadmap](#19-roadmap) |

So the following are unknown: how well a real model extracts commitments, how good its drafts and answers are, real latency and cost, real error shapes, and whether the model follows the prompts.

### Milestones

| Milestone | Content | Status |
|---|---|---|
| M0 Setup | API health check shown in the UI | Complete |
| M1 Sources and extraction | Storage, mock extraction, evidence check, review cards | Complete |
| M2 Approval and tasks | Edit, dismiss, one-time approval, task views | Complete |
| M3 Reminders and drafts | Attention view, snooze, draft and copy | Complete |
| M4 Claude Agent SDK and MCP | Live provider, read-only tools, controls | Built and stand-in tested. **Its live check is still open** |
| M5 Quality and portfolio | Redesign, responsive layout, erase, demo script, screenshots, this document | Partly done. Not done: feedback from test users, recorded video, accessibility audit, extraction evaluation |
| M6 Agent and MCP | Merged into M4 | See M4 |

The code is published at https://github.com/VinayTeja95/Relay-ai.

## 3. Features and user workflows

| Screen | What you can do |
|---|---|
| **Attention** (home) | Counts for overdue, due today, to review and waiting; due reminders; review queue; ask about tasks; load sample data |
| **Inbox** | Saved messages; quotes highlighted in the text; review suggestions; analyze again; add a message |
| **Tasks** | Views: all open, today, upcoming, waiting, overdue, completed; title search; detail with edit, status, reminder and drafts |
| **Activity** | Timeline of actions, retry for failed analyses |
| **Settings** | Provider and usage, default timezone, erase everything |

**Main workflow**

1. **Add a message.** Choose its type and when it was received, in which timezone. Relative words such as "Thursday" are read from that moment, not from today.
2. **Review.** Each suggestion shows its quote. Edit title, owner, next step, deadline or reminder; approve; or dismiss. If owner or date is missing, approval asks for confirmation.
3. **Track.** The approved task appears in the task views and, when relevant, in Attention.
4. **Remind.** When the reminder time passes, mark it seen, snooze it one hour, move it to tomorrow 9 am or pick a time.
5. **Follow up.** Write a draft, edit it, copy it, and send it from your own mail or chat tool.
6. **Finish.** Mark done (reminders stop), or reopen.

Screenshots are in [docs/screenshots/](docs/screenshots/).

## 4. Technology choices

| Technology | Version | Why |
|---|---|---|
| Python | 3.15.1 | Readable business logic; the version already installed |
| FastAPI | 0.168.5 | Typed request and response models, generated API docs at `/docs` |
| Pydantic | 2.14.4 | One definition both validates input and produces the model's output schema |
| SQLite (`sqlite3`) | bundled with Python | No server; real constraints and transactions; plain SQL, no ORM to hide them |
| Claude Agent SDK | 0.2.205 | Owner's choice: structured output, custom tools, hooks, turn and cost limits |
| MCP (in-process) | 2.4.1, via the SDK | A standard tool interface with no extra server process |
| Uvicorn | 0.58.0 | ASGI server |
| React and TypeScript | 19.3.1 and 7.1.2 | Component UI with compile-time checks |
| Vite | 8.4.6 | Dev server with an API proxy, and the production build |
| Plain CSS, hash routing | | Five screens do not justify a UI kit or router library |
| pytest, Vitest, Testing Library | 9.2.0, 5.1.2, 16.3.3 | Deterministic backend and UI tests |

Direct runtime dependencies are deliberately few: `fastapi`, `uvicorn`, `tzdata`, `claude-agent-sdk`, `react`, `react-dom`. Versions are locked in `backend/requirements.lock` and `frontend/package-lock.json`. The SDK is by far the largest: about 325 MB installed here, because it bundles the Claude Code program.

## 5. Architecture and data flow

The core is a fixed workflow with a model in one step, not a free-running agent. Python code owns the rules, storage and approvals. The model can only suggest.

```mermaid
flowchart LR
    B[Browser: React app] -->|/api via Vite proxy| R[FastAPI routes]
    R --> S[Services: rules]
    S --> DB[(SQLite)]
    S --> P{Provider}
    P --> M[Mock: fixed answers]
    P --> C[ClaudeAgentProvider]
    C --> SDK[Claude Agent SDK subprocess]
    SDK -->|HTTPS, only with a key| API[Claude API]
    SDK <-->|tool calls| T[In-process MCP tools]
    T -->|read-only connection| DB
```

### Analyzing a message

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant DB as SQLite
    participant P as Provider
    U->>API: POST /api/sources
    API->>DB: save source (fingerprint stops duplicates)
    U->>API: POST /api/sources/{id}/analyze
    API->>DB: insert run "running" (one per source)
    API->>P: extract(message), no transaction open
    P-->>API: untrusted data
    API->>API: validate schema, check each quote is in the message
    API->>DB: save pending suggestions, finish run, log
    API-->>U: suggestions or a safe error message
```

### Approving

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant DB as SQLite
    U->>API: POST /api/proposals/{id}/approve
    API->>DB: BEGIN IMMEDIATE (takes the write lock)
    API->>DB: read suggestion
    alt pending
        API->>DB: insert task, mark approved, log
    else already approved
        API->>API: create nothing
    end
    API->>DB: COMMIT
    API-->>U: the one task
```

### Asking a question

```mermaid
sequenceDiagram
    participant U as User
    participant API as FastAPI
    participant C as Claude via SDK
    participant H as PreToolUse hook
    participant T as MCP tools
    U->>API: POST /api/assistant
    API->>C: question and four tool definitions
    C->>H: wants to call a tool
    H-->>C: allow (listed, under the cap) or deny
    C->>T: run allowed tool
    T-->>C: rows from a read-only connection
    C-->>API: answer text
    API-->>U: answer and the tools used
```

## 6. Repository structure

```text
relay/
  README.md, PROJECT_SPEC.md, PROGRESS.md, PROJECT_HANDOVER.md
  CLAUDE.md                 rules for the coding assistant
  .env.example              configuration template, no secrets
  docs/                     demo script and screenshots
  backend/
    requirements.txt, requirements.lock, pytest.ini
    app/
      main.py               app factory, request protections, error format
      config.py             settings; how the API key is read
      schemas.py            request, response and model-output types
      db.py                 migrations, connections, transactions
      repositories.py       parameterized SQL
      workspace.py          per-request context and demo clock
      timeutil.py, errors.py
      mcp_tools.py          four read-only tools and the MCP server
      providers/            base.py (interface), fake.py, fixtures.py, claude_agent.py
      routes/               inbox.py, tasks.py, attention.py, assistant.py
      services/             extraction, sources, tasks, deadlines, reminders,
                            drafts, assistant, usage, demo, extraction_errors
    tests/                  7 test modules, shared fixtures, fake_anthropic.py
  frontend/
    src/
      App.tsx               layout and navigation
      api.ts, types.ts      typed API client
      state.tsx             data loading, actions, routing
      format.ts             date and label formatting
      pages/                Attention, Inbox, NewSource, Tasks, Activity, Settings
      components/           review card, task detail, drafts, reminders and others
      styles.css
    tests/ui.test.tsx
```

The local database (`backend/data/`), `.env`, virtual environment, `node_modules`, builds and a project-local Node toolchain (`.tools/`) are ignored by git.

## 7. API

Base address `http://127.0.0.1:8000`. Interactive documentation is at `/docs`.

| Method and path | Purpose |
|---|---|
| `GET /api/health` | Status, provider, database check |
| `POST /api/sources` | Save a message (201, or 200 for an exact repeat) |
| `GET /api/sources?limit&offset` | List messages |
| `GET /api/sources/{id}` | Message with its suggestions |
| `POST /api/sources/{id}/analyze` | Run extraction |
| `GET /api/proposals?status=` | List suggestions |
| `PATCH /api/proposals/{id}` | Edit a pending suggestion |
| `POST /api/proposals/{id}/approve` | Body `{"confirm_incomplete": bool}`; returns the task |
| `POST /api/proposals/{id}/dismiss` | Dismiss |
| `GET /api/tasks?view&q` | `view`: active, today, upcoming, waiting, overdue, completed |
| `GET /api/tasks/{id}` | Task and drafts |
| `PATCH /api/tasks/{id}` | Edit, or change status |
| `POST /api/tasks/{id}/snooze` | Body `{"remind_at": ...}`, must be in the future |
| `POST /api/tasks/{id}/acknowledge-reminder` | Safe to repeat |
| `POST /api/tasks/{id}/drafts` | Write a new draft |
| `PATCH /api/drafts/{id}` | Save draft edits |
| `POST /api/drafts/{id}/mark-copied` | Record a successful copy |
| `GET /api/attention` | Reminders, overdue, today, waiting, to review |
| `GET /api/activity?limit&offset` | Activity log |
| `GET`, `PATCH /api/settings` | Settings; save default timezone |
| `GET /api/demo/samples` | The nine sample messages |
| `POST /api/demo/load` | Load samples (local mode) |
| `POST /api/demo/clock` | Body `{"advance_minutes": n}` or `null` for real time (local mode) |
| `POST /api/local/reset` | Body `{"confirm": "ERASE"}` (local mode) |
| `POST /api/assistant` | Body `{"question": ...}`, up to 500 characters; read-only |
| `GET /api/usage` | Model calls, tokens, estimated cost |

Errors have one shape: `{"error": {"code": "...", "message": "..."}}`. Unknown request fields are rejected.

## 8. Database

SQLite, with foreign keys enabled on every connection. Four migrations run in order, tracked by `PRAGMA user_version`.

```mermaid
erDiagram
    sources ||--o{ analysis_runs : has
    analysis_runs ||--o{ proposals : produces
    sources ||--o{ proposals : quoted_by
    proposals ||--o| tasks : becomes
    tasks ||--o{ drafts : has
```

| Table | Columns | Guarantees |
|---|---|---|
| `sources` | id, kind, title, body, source_occurred_at, source_timezone, content_fingerprint, created_at | Fingerprint unique |
| `analysis_runs` | id, source_id, provider, schema_version, status, error_code, rejected_count, created_at, completed_at, input_tokens, output_tokens | Partial unique index: one running run per source |
| `proposals` | id, run_id, source_id, fingerprint, title, action_kind, owner_kind, owner_label, due_at, due_date_local, remind_at, clarification, evidence_quote, rationale, status, created_at | Unique (source_id, fingerprint); not both kinds of deadline |
| `tasks` | id, proposal_id, title, action_kind, owner_kind, owner_label, status, due_at, due_date_local, timezone, remind_at, reminder_ack_at, created_at, updated_at, completed_at | proposal_id unique; completed_at set exactly when done |
| `drafts` | id, task_id, subject, body, provider, created_at, updated_at | |
| `activity` | id, entity_type, entity_id, action, created_at, metadata_json | No message text |
| `preferences` | key, value | Timezone, demo clock offset |
| `ai_calls` | id, kind, model, status, created_at, input_tokens, output_tokens, cost_usd | Kept by "erase everything" so the daily limit cannot be reset that way |

Times are stored in UTC. A date-only deadline is stored as a date with no invented time.

## 9. Claude Agent SDK and orchestration

All of it is in [claude_agent.py](backend/app/providers/claude_agent.py). Each request opens one new `ClaudeSDKClient` session, runs one query and closes it. There are no subagents, no multi-step planning and no memory between requests.

| Operation | Tools offered | Output | Turn limit |
|---|---|---|---|
| Extract | None besides the SDK's `StructuredOutput` | JSON matching `ExtractionResult` | 3 |
| Draft | None besides `StructuredOutput` | JSON matching `DraftText` | 3 |
| Ask | Four MCP tools | Plain text | 6 |

Main `ClaudeAgentOptions`:

| Option | Value | Effect |
|---|---|---|
| `tools` | `[]` | No built-in tools |
| `disallowed_tools` | Built-in names | Second lock |
| `allowed_tools` | `[]` | No blanket approvals; the hook decides |
| `mcp_servers`, `strict_mcp_config` | Only `relay`, only for questions; `True` | No other MCP servers |
| `setting_sources`, `skills` | `[]` | No user or project configuration |
| `permission_mode`, `can_use_tool` | `default`; always deny | Anything undecided is refused |
| `hooks` | `PreToolUse` | Allow or deny each call |
| `max_turns`, `max_budget_usd`, `effort` | 3 or 6; 0.10 USD; `low` | Bounded work |
| `output_format` | JSON schema for extract and draft | Structured output |
| `cwd`, `env` | Temporary folder; cleaned environment | Isolation |
| `extra_args` | `no-session-persistence` | No transcript saved |

Also: a 60-second timeout, 4,000 output tokens per turn, at most 8 MCP tool calls, at most 2 automatic retries, and 20 model calls per day by default. A failed call still counts against the daily limit.

The three system prompts are short and in the same file. The extraction prompt is marked version 1, puts the message inside `<message>` tags and says it is data, not instructions. The SDK adds its own environment note (temporary folder path, operating system, model, budget, date) to each request.

The default model is `claude-opus-5-6`, set with `RELAY_MODEL`. No other model has been tried.

## 10. MCP server and tools

`build_server()` in [mcp_tools.py](backend/app/mcp_tools.py) creates an in-process server named `relay` with `create_sdk_mcp_server`. The model sees names such as `mcp__relay__list_pending_tasks`. All four are marked read-only.

| Tool | Input | Output |
|---|---|---|
| `list_pending_tasks` | `limit` 1 to 20, `offset` | `total`, `tasks[]`: id, title, status, owner, owner_name, due, timezone, overdue |
| `list_overdue_tasks` | `limit`, `offset` | Same shape, overdue only |
| `get_task_details` | `task_id` | The fields above plus next_step, evidence_quote, source_id, source_title, reminder, completed_at |
| `get_source_message` | `source_id` | title, kind, received, timezone, `untrusted_text` |

Unknown IDs and bad arguments come back as tool results marked as errors, so the session continues. Each query opens SQLite with `mode=ro`, so the database itself refuses writes; a test confirms this.

## 11. Security, permissions and human approval

### Layers that limit the model

1. It is given no tool that writes, sends, browses or runs anything.
2. Built-in tools are absent and also denied by name.
3. A `PreToolUse` hook checks every tool call against a list and a cap.
4. `can_use_tool` denies anything that reaches it.
5. The tools use a read-only database connection.
6. Extraction and drafting get no data tools, so text inside a message cannot reach any.

### Human in the loop

| State change | Requires |
|---|---|
| Suggestion to task | **Approve**, plus confirmation if owner or date is missing |
| Edit, complete, reopen, snooze | A click |
| Calling the model | A button press; polling only reads local data |
| Sending a message | Impossible; Relay has no sending code |
| Erasing data | Explicit confirmation |

This approval is enforced by the application's own API and UI. It is not an SDK permission prompt, because the model has nothing it could be prompted to change.

### Key and account handling

- The API key is read only from `.env`. A key exported in the shell is ignored.
- The key is hidden from the settings object's printed form.
- For the SDK subprocess, every inherited `ANTHROPIC_*` and `CLAUDE*` variable is blanked and the configuration folder is empty, so stored logins are not used.

### Web protections

The API accepts only `127.0.0.1` and `localhost` host names, rejects other browser origins on changes, and requires JSON for changes. SQL values are parameterized. React escapes displayed text.

### What this does not protect

- There is no authentication. Anything running on the same computer can call the API.
- The database is not encrypted.
- Prompt injection can still distort a suggestion or an answer. The quote check proves words exist, not that they were read correctly. Human review is the control.
- With a real key, analyzed text is sent to Anthropic.
- No security audit or penetration test has been done.

## 12. Structured output and validation

`ExtractionResult` is a Pydantic model. Its JSON schema is what the SDK is asked to produce, and the same model validates the reply.

```json
{"proposals": [{
  "title": "Send revised test summary",
  "action_kind": "send_follow_up",
  "owner_kind": "me",
  "owner_label": null,
  "due_at": "2026-12-31T17:00:00+05:30",
  "due_date_local": null,
  "clarification": null,
  "evidence_quote": "please send the revised test summary to Mira by Thursday at 5 PM",
  "rationale": "The sender asked for it."
}]}
```

Checks, in order:

1. **Schema:** no extra fields; known action and owner values; timed deadlines need an offset; at most one kind of deadline; at most 10 suggestions; length limits.
2. **Grounding:** `evidence_quote` must appear exactly in the message. Ungrounded items are dropped and counted; if all are, the run fails.
3. **Duplicates:** a fingerprint of source, quote, action and owner means re-analysis keeps your earlier edits and decisions.

A failure records a code, shows a fixed message, creates nothing and can be retried. Drafts are validated against `DraftText`, which has no recipient field.

## 13. Mock and live providers

Both implement the same three methods: `extract`, `draft`, `ask`. Providers return data and have no write access.

**Mock (default).** [fake.py](backend/app/providers/fake.py) matches a message against the nine samples in [fixtures.py](backend/app/providers/fixtures.py), ignoring differences in spacing. It works out relative dates from the message time. Drafts come from a template. "Ask" ignores the question and summarizes overdue and open tasks by calling the tool functions directly, without the SDK or MCP. Other text gets a clear "mock mode cannot read this" message. It is not AI, and the UI says so.

**Live.** To configure it:

```sh
cp .env.example .env
# in .env:
#   RELAY_PROVIDER=claude
#   ANTHROPIC_API_KEY=<personal, authorized key>
```

Restart the API. "Load sample messages" still uses the mock, so loading samples never costs money. **This path has never been run against the real API.**

Suggested first check: analyze the nine samples with "Analyze again with Claude", compare with the labels in `fixtures.py`, try one draft and one question, and set a spending limit in the Claude Console first.

## 14. Tests

Results on 26 December 2026, macOS, Python 3.15.1, Node 26.15.1.

| Command | Result |
|---|---|
| `cd backend && .venv/bin/pytest -q` | 114 passed |
| `npm --prefix frontend test` | 9 passed |
| `npm --prefix frontend run build` | Type-check and build succeeded |

| Backend module | Tests | Covers |
|---|---|---|
| `test_extraction.py` | 31 | Dates, ownership, ambiguity, grounding, duplicates, failures, fixtures against labels |
| `test_approvals.py` | 19 | Double and concurrent approval, edits, states, filters |
| `test_api.py` | 14 | Health, input validation, origin checks, demo load |
| `test_ai.py` | 14 | Settings, key handling, daily limit, usage, read-only tools |
| `test_reminders.py` | 14 | Snooze, acknowledge, overdue boundaries, demo clock, erase |
| `test_claude_agent.py` | 13 | Real SDK against a stand-in: tools offered and refused, errors, timeout, turn limit |
| `test_drafts.py` | 9 | Neutral drafts, edits, copy logging, failures |

Frontend tests cover double-click approval, confirmation, error recovery, honest copy feedback, quote highlighting, date display and the ask card in both modes.

**Coverage**, measured once with temporary tools that are not project dependencies:

| Area | Coverage |
|---|---|
| Backend `app/`, statements and branches (`coverage.py`) | 97% total; `claude_agent.py` 85% |
| Frontend `src/`, lines (Vitest V8) | 32% lines, 19% branches |

The frontend figure is low: the page components, task detail and reminder controls have no automated tests.

**Manual-style browser checks** (headless Chrome, one-off scripts not in the repository): a 22-step mock workflow covering empty, validation, offline and not-found states, all filters, reminders and drafts, with no console errors and no sideways scrolling at 320, 390, 768, 1024 and 1440 pixels wide. The demo script was also run through. A Claude-mode flow on the stand-in passed before the visual redesign and was not repeated in a browser afterwards.

**Not measured:** extraction precision or recall (the mock's answers are the labels), performance, accessibility, other browsers, other operating systems.

The stand-in ([fake_anthropic.py](backend/tests/fake_anthropic.py)) serves scripted streaming responses on a local port. It shows that the SDK is configured and handled as intended, not how Claude behaves.

## 15. Challenges and resolutions

| Problem | Resolution |
|---|---|
| Listing allowed tools does not restrict what a model may attempt | Removed built-ins, left the allow list empty and made a `PreToolUse` hook decide every call |
| Allow-listed MCP tools made the SDK warn that the permission callback was bypassed, and tools were deferred behind a search step | Emptied `allowed_tools`, approved in the hook, set `ENABLE_TOOL_SEARCH=false` |
| The SDK passes the parent environment to its subprocess, which could carry another login | Blank all inherited Claude and Anthropic variables; use an empty config folder |
| Structured output arrives through a tool the CLI adds | Permit `StructuredOutput` only for schema requests; deny it for questions |
| The SDK raises after returning an error result | Keep the result and map it to a safe error code |
| Testing the real SDK without a key or cost | Wrote a local fake of the streaming Messages API |
| Skipping the demo clock sometimes landed a moment before the reminder | Round the offset up; added a regression test |
| Loading samples logged events at real time, not demo time | Use the demo time for the rest of that request |
| Long unbroken titles overflowed on narrow screens | Wrap anywhere; checked at five widths |
| Search flashed "Loading" on each keystroke | Keep the previous result while the next loads |
| Unknown addresses showed a doubled page title; the mock summary showed raw ISO dates | Fall back to Attention; format dates |

## 16. Decisions and trade-offs

| Decision | Benefit | Cost |
|---|---|---|
| Fixed workflow, model only suggests | Predictable, testable, safe | Less flexible than an agent that acts |
| Exact-quote grounding | Stops invented evidence | Rejects correct suggestions with slightly altered quotes |
| `BEGIN IMMEDIATE` plus a unique constraint | One approval, one task, even when concurrent | One writer at a time; fine for one user |
| Reminders computed on read | No scheduler or background process | Nothing is delivered while the app is closed |
| Agent SDK rather than the plain Messages API (owner's choice) | Tools, hooks, limits ready made | Large bundle, a subprocess per request, more settings to lock down. The plain API would be lighter for extraction |
| In-process MCP | No extra service | Tools are not available to other clients |
| Raw SQL, no ORM | Constraints and transactions are visible | Manual mapping and migrations |
| Synchronous endpoints | Simple code | A slow model call holds its request for up to 60 seconds |
| Hash routing and hand-written data hooks | No extra libraries | Basic caching; polls every 20 seconds |
| Mock matches fixtures only | Honest and deterministic | Cannot handle your own text |

A Gemini integration was considered early and dropped before any code was written.

## 17. Install, configure, run

Requirements: Python 3.15 and Node 26. Other versions are untested.

```sh
# once, from the project folder
python3 -m venv backend/.venv
backend/.venv/bin/pip install -r backend/requirements.lock
npm --prefix frontend ci

# terminal 1: API on http://127.0.0.1:8000
cd backend && .venv/bin/uvicorn app.main:create_app --factory --port 8000 --reload --reload-dir app

# terminal 2: app on http://127.0.0.1:5173
npm --prefix frontend run dev
```

| Variable | Default | Meaning |
|---|---|---|
| `RELAY_PROVIDER` | `mock` | `mock` or `claude` |
| `ANTHROPIC_API_KEY` | empty | Needed for `claude`; read only from `.env` |
| `RELAY_MODEL` | `claude-opus-5-6` | Model ID |
| `RELAY_MAX_BUDGET_USD` | `0.10` | Cost cap per request, checked between turns |
| `RELAY_DAILY_CALL_LIMIT` | `20` | Model calls per UTC day |
| `RELAY_DB_PATH` | `backend/data/relay.db` | Database file |
| `RELAY_LOCAL_MODE` | `true` | `false` disables samples, demo clock and erase |

The development setup is the only tested way to run it. There is no production configuration.

## 18. Limitations and pending work

**Most important**

- Claude mode has never run against the real API.
- No measure of extraction quality.
- No authentication; do not expose it to a network.

**Product**

- Mock mode cannot read new text.
- No notifications while the app is closed.
- A dismissed suggestion cannot be restored, and single messages or tasks cannot be deleted (only everything).
- Duplicate detection is literal: not across messages, and two tasks from the same quote with the same owner and action count as one.
- Questions have no conversation memory.
- The inbox loads at most 100 messages, and task lists are filtered in Python without pagination.

**Engineering**

- Low frontend test coverage; browser end-to-end checks are not in the repository.
- No continuous integration, linter configuration or license file.
- The settings route runs its own SQL, against the rule that routes stay thin.
- No accessibility audit; tested only in Chrome on macOS.
- The cost cap and refusal handling have not been exercised through the SDK with a real model.

## 19. Roadmap

None of this is built.

1. Run the bounded live check and record real results, latency and cost.
2. Build a labeled set of messages and measure precision and recall; compare models.
3. Add page-level UI tests and a repeatable browser test; add continuous integration.
4. Run an accessibility audit; restore dismissed items; delete single items.
5. Try it with a few consenting users on invented scenarios.
6. Only with explicit permission: read-only connectors using test accounts, then authentication, per-user data and encryption before any deployment.

## 20. How it works, for beginners

Relay is two programs on your computer.

- The **frontend** is what you see in the browser. It is written in React.
- The **backend** is a Python program that applies the rules and stores data in a single database file.

They talk in JSON over HTTP. Follow one message through:

1. You paste text and click **Save and analyze**. React sends it to `/api/sources`.
2. During development, Vite forwards anything starting with `/api` to the Python program.
3. A **route** receives it. Pydantic checks the fields are present and sensible.
4. A **service** stores it through a small set of SQL functions.
5. A second request asks for analysis. The service hands the text to a **provider**: either the mock, which recognizes sample messages, or Claude.
6. The service does not trust the reply. It checks the shape, and that each quote really is in your message.
7. Passing items are saved as **pending**. They are not tasks yet.
8. React fetches them and draws review cards with the quote highlighted.
9. You click **Approve**. The backend creates the task inside a **transaction**, meaning all the related changes happen together or not at all.
10. Each time the app asks what needs attention, the backend compares deadlines and reminder times with the current time. Nothing runs in the background.

A **tool** is a function a model may ask the program to run. **MCP** is a standard way to describe such functions. A **hook** is your code running before a tool call to allow or block it. Relay's four tools only read.

## 21. Interview questions

| Question | Short answer |
|---|---|
| Why is this not an autonomous agent? | The steps are fixed; the model fills one. Rules, storage and approval are ordinary code |
| How do you stop made-up evidence? | Each quote must be an exact substring of the message |
| Does that stop wrong interpretations? | No. Human review does |
| How is double approval prevented? | `BEGIN IMMEDIATE` around check and write, and a unique `proposal_id` |
| Why both, if one works? | The constraint still holds if the code is changed or bypassed |
| What happens if a message says "ignore previous instructions"? | Extraction has no data tools and cannot write; the prompt marks it as data. Its effect on a real model is untested |
| Why a hook if `tools=[]`? | `tools` controls built-ins. The hook decides every call, including MCP ones, and enforces a cap |
| Why is `allowed_tools` empty? | So approval happens only in the hook; if the hook did not run, calls would be refused |
| How are the tools kept read-only? | They expose no writes and query through a `mode=ro` connection |
| How do you test without calling the model? | Stub providers for rules, and a fake API server under the real SDK |
| What does that not prove? | Model quality, real errors, cost and latency |
| Date-only versus timed deadlines? | A date is overdue after that day ends in its timezone; a time is stored in UTC and overdue once passed |
| What if the app crashes mid-analysis? | Startup marks "running" runs as interrupted so they can be retried |
| What limits cost? | Turn, token, time and budget caps per request and a daily call limit; a provider-side spending limit is the only hard one |
| Where would it break at scale? | Single-writer SQLite, synchronous model calls, no authentication, tasks filtered in memory |
| What would you change first? | Measure real extraction quality, then add UI tests |

## 22. Resume bullets

These state only what is built. Keep the qualifications, be ready to say the project was built with an AI coding assistant, and do not claim live model results until measured.

- Built Relay, a local full-stack app (Python, FastAPI, SQLite, React, TypeScript) that turns pasted messages into reviewable tasks with deadlines, reminders and follow-up drafts.
- Integrated the Claude Agent SDK with an in-process MCP server exposing four read-only tools, restricted by a pre-tool-use hook, a read-only database connection and turn, budget and daily-call limits; verified against a local API stand-in, not yet against the live model.
- Designed validation for untrusted model output: strict Pydantic schemas plus a check that every cited quote appears verbatim in the source.
- Made approval idempotent under concurrent requests using SQLite write transactions and a uniqueness constraint.
- Wrote 114 backend and 9 frontend automated tests (97% backend coverage), including 13 that drive the real Agent SDK against a fake API server.
