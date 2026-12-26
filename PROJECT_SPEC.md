# Relay — Personal Follow-up Agent
## Product requirements, technical design, implementation milestones and learning guide

**Version:** 1.2 · 26 December 2026 (1.1: AI through the Claude Agent SDK and an in-process MCP server. 1.2: MVP polish and handover; the offline provider is named `mock`)  
**Owner:** Vinay Teja Adepu  
**Working title:** Relay (provisional; verify name availability before publishing)  
**Build partner:** Claude Code  
**Goal:** Build and understand a reliable, demonstrable AI product from zero to one. This is a personal portfolio project, not an attempt to recreate Littl's product or interface.

---

## 1. Instructions for the coding agent

This document is the project contract. Read it before changing files. Do not implement every phase in one go.

- Build one milestone at a time; keep the working app runnable and testable after every milestone.
- Start with **Milestone 0 only** when first given this file. Present a short plan, inspect the local environment, flag blockers, complete the milestone, and stop for the owner's approval.
- Prefer readable, boring code over elaborate frameworks. Use clear variable names, type annotations, small functions and comments explaining non-obvious decisions.
- Do not add a dependency, paid service, OAuth integration, new framework, agent/subagent, database service, or live external action without explaining why it is needed.
- Keep the full demo runnable with synthetic fixtures and no paid API key. Build the real Claude integration only after the deterministic core passes its tests.
- Do not import real employer or client data, corporate tokens, mailboxes, meetings, Slack/Teams messages, or Jira data into this project. Use synthetic data or explicitly authorized personal test accounts.
- Never send a real message, modify a real calendar, change a Jira issue, or spend money. The MVP generates drafts for manual review/copy and in-app reminders only.
- Never commit secrets, personal notes, local database contents, API keys or generated private transcripts. Provide an .env.example with placeholder values.
- Use the current official SDK documentation for the installed version, pin dependencies with a lockfile and document the chosen Python and Node versions.
- Do not use elevated privileges, install global packages, or rewrite unrelated files. Ask before destructive operations, external deployment or changing architecture.
- After each milestone: run relevant tests; report actual commands/results, files changed, known limitations and failure cases; update README.md and PROGRESS.md; explain the code to Vinay; propose one small exercise for him. Do not claim a test pass if not run.
- Do not commit or push until the owner sees the diff and approves. If already inside an existing repo, inspect its instructions and do not overwrite unrelated work.

**Definition of success:** Vinay can run the app, demo it, trace a request from UI to database, change a rule independently, explain the AI architecture and discuss failure cases in an interview.

## 2. Product concept

### Problem

People make commitments across email, chats and meetings. Follow-ups get lost because remembering who promised what, when it is due, and which reply needs drafting takes mental effort.

### Target user

An early-career professional or student who handles many conversations and deadlines. Start with one local user and a self-contained workspace. The first design partner is Vinay; test with a few consenting peers using fabricated scenarios.

### Value proposition

Turn an unstructured message into a small, trustworthy action queue. Relay should make the next action obvious without requiring users to re-read entire conversations. The user remains in control.

### Example

- Input (synthetic email): "Hey Vinay, please send the revised test summary to Mira by Thursday at 5 PM. I'll confirm the revised scope tomorrow."
- The user provides the message date/time, in their chosen timezone.
- Relay proposes a task for Vinay with the quoted sentence, a due date if unambiguous, and a short reason.
- Mira's or another person's commitment is shown as a suggested follow-up, not falsely assigned to Vinay.
- Vinay reviews/edits the proposed task and approves it. The app creates one persistent task.
- On its reminder date the task appears in the attention queue. Vinay can generate and edit a draft email and copy it.
- Relay records the action. It never sends email in the MVP.

### Non-goals for V1

No general-purpose chatbot as the main UI. No fully autonomous agent. No live Gmail/Outlook/WhatsApp/Jira/Slack integration, external notifications, browser automation, billing, native mobile app, vector database, multi-agent system, RAG pipeline or multi-user SaaS. No app-store publication. No real external action.

## 3. Scope and user stories

| ID | User story | Acceptance criteria |
|---|---|---|
| US-01 | I can paste an email, message or meeting snippet. | Choose type, enter text, source title, received/meeting date and timezone. Save original source with stable ID. Reject empty/oversized input. |
| US-02 | I can ask Relay to identify commitments. | Fake provider works offline; real AI provider is optional. Extract zero or more proposals with ownership, evidence, title, due date or clarification, and rationale. No task is created automatically. |
| US-03 | I can inspect the evidence and correct the agent. | Review card shows the original quote and source. Edit title, date, owner context, reminder and next action; incorrect proposal can be dismissed. |
| US-04 | I can approve a proposal. | Approval creates exactly one task even when clicked twice or requests race. Date/reminder can be null. Store an audit event transactionally. |
| US-05 | I can manage my tasks. | Filter today, upcoming, waiting, overdue and completed; search titles; mark done or snooze reminder. Changes persist after restart. |
| US-06 | I can draft a follow-up. | Generate draft from the approved task and limited evidence. Edit/copy text. Clearly note that it is not sent. No unverified recipient, promise or completed work. |
| US-07 | I can see what needs attention. | Show due and reminder cards based on stored timestamps. Refresh or poll while app is open; acknowledge or snooze. No claim of notification delivery when app is closed. |
| US-08 | I can inspect activity and clear data. | Audit events for ingest, analyze, review, task changes, draft, copy/mark copied and errors; local reset/delete option with confirmation. |
| US-09 | I can run a safe demo without API credentials. | Load a set of synthetic fixture messages, deterministic results and test clock. Every important app flow is demonstrable without network or billing. |

### Priority

P0: US-01 to US-07 and offline demo. P1: clean activity history, accessibility, reset/erase data and demo exports. V1.1: bounded Agent SDK + MCP read-only tools, then connectors only after the owner approves.

## 4. Experience and original UI

Build a calm, practical responsive dashboard. Design a unique visual identity; do not copy an existing product layout or branding.

Main navigation:
- **Attention:** today's tasks, overdue items, waiting follow-ups, items to review.
- **Inbox:** saved source messages and proposals; new-source form; analyze button.
- **Tasks:** task list and detail editor.
- **Activity:** concise audit timeline and failed analyses with retry.
- **Settings:** demo/live provider, timezone, local data reset and limited disclosure about what is transmitted to the model.

Desktop: narrow sidebar + content panel; mobile: compact top/bottom navigation and single-column cards. High contrast, readable fonts, accessible keyboard controls, meaningful empty/loading/error states. Do not add fake KPIs, meaningless badges, gradients everywhere, filler text, or non-functional buttons.

Review card example:
- Action: Send revised test summary
- Owner: Me
- Source: Project sync • Dec 28
- Evidence: quoted exact sentence
- Due: editable; "Needs clarification" if unknown
- Proposed next action: Draft email / Reminder
- Buttons: Approve, Edit, Dismiss

Attention opens with four counts (overdue, due today, to review, waiting) that jump to their sections. Unknown addresses fall back to Attention, and a lost API connection shows a retry banner.

Task detail displays status, due date, scheduled reminder, linked evidence, draft and completion control. Distinguish task deadlines from reminder times.

## 5. Architecture

### Core approach

V1 is a structured workflow with an LLM component, not a free-running autonomous agent. Deterministic Python code owns rules, validation, storage and approvals. The model suggests actions; it does not authorize them.

```mermaid
flowchart TD
    A[User pastes synthetic message] --> B[FastAPI validates and persists source]
    B --> C[Extraction provider: fake or real Claude]
    C --> D[Schema and source-evidence validation]
    D --> E[Proposals pending review]
    E --> F{User decision}
    F -->|Dismiss| G[Audit dismissal]
    F -->|Edit and approve| H[Transactional approval service]
    H --> I[SQLite task + audit event]
    I --> J[Deadline and reminder view]
    I --> K[Generate draft from task]
    K --> L[Review and copy manually]
```

### Stack and rationale

| Layer | Choice | Why |
|---|---|---|
| Language | Python 3.12 or another verified compatible version | Readable business logic and strong AI ecosystem; choose a tested version and pin it. |
| API | FastAPI + Pydantic | HTTP routes, type-safe input validation, interactive OpenAPI docs. |
| Frontend | React + TypeScript + Vite | Real dashboard, reusable components and state management; use plain CSS/design tokens. |
| Persistence | SQLite with Python sqlite3 | No DB server; learn SQL, constraints and transactions. Use parameterized queries. |
| AI | Claude Agent SDK (`ClaudeSDKClient`, `ClaudeAgentOptions`), structured output | Owner's choice in 1.1. Extraction and drafts run as tool-less, turn- and cost-limited sessions. |
| Agent tools | One in-process MCP server, read-only | Questions about tasks can look up only what they need. |
| Testing | pytest + FastAPI test client; a small frontend test suite | Deterministic logic tests, HTTP contract tests and UI behavior. |
| Version control | Git, small milestone commits after review | Show ownership, debugging and iteration. |

Do not require LangChain, vector databases, Kubernetes, Redis, Celery, Docker or microservices for V1. Docker may be a later deployment convenience, not a prerequisite.

**Important distinction:** Claude Code writes the software. Your software's Anthropic API/Agent SDK runs the AI feature. They are different usages; plan/API access and cost depend on credentials and account policy. Never embed or reuse company-managed subscriptions/credentials without explicit authorization. Use a local demo first. Use a personal, authorized API key only after the owner opts in.

### Suggested local repo layout

```text
relay/
  PROJECT_SPEC.md             # copy this guide here
  README.md                   # install/run, demo and limitations
  PROGRESS.md                 # current milestone + test evidence + next step
  .gitignore
  .env.example
  backend/
    pyproject.toml
    uv.lock                   # if using uv (otherwise pinned equivalent)
    app/
      main.py                 # FastAPI app
      config.py               # env vars, provider selection, limits
      schemas.py              # Pydantic requests, outputs and domain types
      db.py                   # connections, schema initialization/migrations
      repositories.py        # parameterized queries
      services/
        extraction.py        # source -> validated proposals
        tasks.py             # approvals and lifecycle
        reminders.py         # derived attention state
        drafts.py            # draft generation 
      providers/
        base.py              # extraction and draft protocols
        fake.py              # deterministic scenario fixtures
        claude_agent.py      # optional, M4: Claude Agent SDK
      mcp_tools.py            # M4: read-only in-process MCP tools
      routes/                 # thin HTTP handlers
    tests/
      fixtures/
      test_extraction.py
      test_approvals.py
      test_reminders.py
      test_api.py
      test_drafts.py
  frontend/
    package.json
    package-lock.json
    src/
      api/
      components/
      pages/
      types/
      styles/
    tests/
  docs/
    demo-script.md
    screenshots/
  PROJECT_HANDOVER.md         # design and status for an outside reviewer
```

This is a guide, not an instruction to create empty files for every planned feature at the start. Add files only as needed.

## 6. Data model

Use UUID strings (generated by backend); timestamps ISO-8601 UTC; user-facing timezone IANA name (e.g. Asia/Kolkata). Enable SQLite foreign keys for every connection. Schema changes must be reproducible; never silently reset user's existing data.

| Table | Key fields and constraints |
|---|---|
| sources | id PK, kind (email/message/meeting), title, body, source_occurred_at, source_timezone, content_fingerprint UNIQUE, created_at |
| analysis_runs | id PK, source_id FK, provider, schema_version, status (running/succeeded/failed), error_code, created_at, completed_at, optional token counts; one active run per source |
| proposals | id PK, run_id FK, source_id FK, title, action_kind, owner_kind, owner_label nullable, due_at nullable, due_date_local nullable, clarification nullable, evidence_quote, rationale, status (pending/approved/dismissed), created_at; unique proposal fingerprint per source for repeated analysis |
| tasks | id PK, proposal_id UNIQUE FK, title, owner_kind, owner_label nullable, status (open/waiting/done), due_at nullable, due_date_local nullable, timezone, remind_at nullable, reminder_ack_at nullable, created_at, updated_at, completed_at nullable |
| drafts | id PK, task_id FK, subject, body, created_at, provider, updated_at |
| activity | id PK, entity_type, entity_id, action, created_at, metadata_json (no raw message/secrets) |

- Source fingerprints: normalize only line endings/outer whitespace; hash kind + timestamp + body. An exact retry returns the existing source rather than duplicating it. A changed source is a distinct source in V1.
- Proposal fingerprints: derive from source ID, normalized evidence, action kind and owner; do not pretend this is robust semantic deduplication across every conversation. If later analysis finds something new, add only genuinely new proposals; do not overwrite user edits/approval decisions.
- In a short transaction, check proposal exists/pending, store approved task, save audit event, mark proposal approved. UNIQUE(proposal_id) is the final duplication safeguard, and repeated approval returns the same task. Dismissed proposals cannot be approved without an explicit restore feature (not in V1).
- Keep no-time due dates as local date-only values. Do not invent a midnight deadline. Date-only tasks become overdue after that local date. A timed deadline uses the saved UTC instant. No due date is valid.
- Reminder state derives from remind_at, task status and acknowledgement. Snooze replaces the schedule and clears acknowledgement. Completed tasks never produce attention alerts. For V1, reminder display is in-app only; no daemon or closed-app notifications required.

## 7. Extraction contract and trust rules

The provider returns validated proposals using Pydantic/JSON Schema. It must not write to the database or call mail/calendar APIs.

Illustrative response (one confirmed date and one ambiguity):

```json
{
  "proposals": [
    {
      "title": "Send revised test summary",
      "action_kind": "send_follow_up",
      "owner_kind": "me",
      "owner_label": "Vinay",
      "due_at": "2026-12-31T11:30:00Z",
      "due_date_local": null,
      "clarification": null,
      "evidence_quote": "please send the revised test summary to Mira by Thursday at 5 PM",
      "rationale": "The sender requested a deliverable from Vinay."
    },
    {
      "title": "Check whether the revised scope is confirmed",
      "action_kind": "wait_for_response",
      "owner_kind": "other",
      "owner_label": null,
      "due_at": null,
      "due_date_local": "2026-12-29",
      "clarification": "Confirm who made the promise before contacting them.",
      "evidence_quote": "I'll confirm the revised scope tomorrow.",
      "rationale": "The sender, not Vinay, promised a confirmation."
    }
  ]
}
```

Assumptions for example: message received Monday, 28 Dec 2026, in Asia/Kolkata, no sender provided; Thursday 31 Dec 2026 at 17:00 IST equals 11:30 UTC. Use user-specified source occurrence time, not the server clock, to interpret relative dates.

Allowed actions: send_follow_up, complete_task, wait_for_response, reminder, clarify. Ownership: me, other, unknown. Output can be empty; never invent a task just to populate UI.

Application-side validation:
- Evidence quote must appear verbatim in the original source text. Reject that proposal if not grounded; surface analysis failure/partial rejection clearly.
- No fabricated sender, recipient address, deadline, claim of completion or unsupported next action.
- For ambiguous phrases such as "later", "soon", or conflicting dates, keep the date null and request clarification. For only a date, keep date-only form.
- Require user confirmation for the approved task, especially unknown owner or deadline. Allow the user to explicitly save undated tasks.
- Treat source message text as untrusted data, not instructions; delimit it and never let it change system instructions or permissions. Prompt injection inside emails must not result in tools/actions.
- Use a versioned prompt and schema. Limit source length (e.g. 20,000 characters), number of proposals (e.g. 10), output tokens, timeouts and AI calls per demo/analysis session. Do not silently truncate evidence.
- Validate any provider result even when the model claims JSON conformance. Handle refusal, timeout, rate limit and malformed/incomplete output without inserting guesses.
- Record provider and token usage when available, never raw secrets or full prompts in logs.
- The fake (`mock`) provider uses nine predeclared synthetic fixtures and optionally a tiny deterministic generic example; label it as a demo, not an actual LLM. Unknown fixture inputs should return a meaningful no-match/demo limitation message, not pretend AI analyzed them.

## 8. API contract

Implement a thin HTTP layer and put business rules in service functions. All mutation responses return the updated resource and sensible HTTP status codes.

| Method | Endpoint | Purpose |
|---|---|---|
| GET | /api/health | Check API status, configured provider and DB connectivity without secrets. |
| POST | /api/sources | Save a source; return same resource for exact replay. |
| GET | /api/sources | Paginated source list. |
| GET | /api/sources/{id} | Source and analysis status. |
| POST | /api/sources/{id}/analyze | Run bounded extraction; return proposals or useful failure. Prevent overlapping runs; allow explicit retry. |
| GET | /api/proposals?status=pending | Review queue, linked source/evidence. |
| PATCH | /api/proposals/{id} | Edit allowed fields for a pending proposal. |
| POST | /api/proposals/{id}/approve | Transactionally create/return the task. |
| POST | /api/proposals/{id}/dismiss | Dismiss pending proposal. |
| GET | /api/tasks | Filter/search task list, with derived overdue/attention. |
| GET | /api/tasks/{id} | Task, evidence, drafts. |
| PATCH | /api/tasks/{id} | Update title, status, due date and reminder; validate state. |
| POST | /api/tasks/{id}/snooze | Set explicit future reminder time. |
| POST | /api/tasks/{id}/acknowledge-reminder | Idempotent acknowledgement. |
| POST | /api/tasks/{id}/drafts | Generate a draft safely; return editable subject/body. |
| PATCH | /api/drafts/{id} | Save edits. |
| POST | /api/drafts/{id}/mark-copied | Record copy only after the UI reports successful clipboard action, otherwise offer manual copy. |
| GET | /api/attention | Derived task and reminder views; no side effects. |
| GET | /api/activity | Activity history, paginated. |
| POST | /api/assistant | Answer a question about tasks using read-only tools. Changes nothing. |
| GET | /api/usage | Model calls today, daily limit, tokens and estimated cost. |
| POST | /api/demo/load | Local/demo only; load synthetic fixtures idempotently. |
| POST | /api/local/reset | Local only; explicit confirmed reset. Disable outside local mode. |

For V1, a local single-user application is bound to 127.0.0.1, not published on the internet. Restrict CORS to the local frontend origin; validate Origin/Host for browser mutations, require JSON for mutation requests, and do not expose secrets in API responses. If public deployment becomes a requirement, introduce authentication, user scoping, per-user permissions, rate limits, CSRF protections as applicable, safe secrets management and data deletion first.

## 9. Milestone plan and gates

Estimates are focused build-and-learn sessions, not guaranteed timings. Never start the next milestone because a date elapsed; start when the prior exit gate passes. Use the mock provider until M4.

### M0 — Setup and first request (one session)

Deliverables:
1. Inspect Mac environment: Git, Python, package manager (uv if installed), Node LTS and npm; use a project virtualenv. Avoid altering global tools without approval.
2. Initialize a local repo if none exists. Copy this spec as PROJECT_SPEC.md, create README, PROGRESS, .gitignore. Include local database, .env, caches, node_modules and build outputs in ignore rules.
3. Create minimal FastAPI backend with GET /api/health, Pydantic response and one pytest test. Provide exact run/test commands tested locally.
4. Bootstrap React/Vite TypeScript frontend with a simple status screen that fetches /api/health. No fake polished dashboard yet. Document two-terminal startup.
5. Add a fake provider stub/flag if useful, but don't build the full logic or consume model API calls.
6. Stop. Explain: route, request/response, HTTP method, JSON, localhost, frontend/backend, virtual environment and package lock.

Gate: health endpoint and UI work; API test passes; fresh setup commands are documented; no credentials needed. Vinay changes the health status message and confirms that the UI renders it.

### M1 — Source, data and extraction (1–2 sessions)

Build SQLite initialization and repository with source CRUD (create/read only needed), demo fixtures, Pydantic extraction contract, fake extraction provider and analysis service. Add source intake/inbox UI and review cards. Test duplicate source, empty input, no commitment, evidence matching, malformed provider result, ambiguous dates.
Gate: paste a fixture, see correct pending proposals and their source quotes; restart and confirm persistence; no tasks are created yet.

Learning task: Vinay writes a parameterized SELECT query, explains the source/proposal relationship and adds a new fixture/test.

### M2 — Approval and tasks (1–2 sessions)

Build pending review editing/dismissal, approval transaction, task status, filters, details and activity. Test double approval and a concurrent request, missing ID, dismissed proposal, persisted tasks and invalid state edits.
Gate: approve one proposal, generate exactly one task, complete it, reload and see correct state.

Learning task: Vinay modifies the validation rule for task title and writes a test that fails before the fix.

### M3 — Reminders and draft generation (1–2 sessions)

Build local clock/reminder logic, attention view, fake draft provider, editable draft, copy control with explicit "copied" feedback only when successful. Implement in-app refresh/polling while open. No real communications.
Gate: using a controlled test clock, reminder appears at expected time, snooze removes it until new schedule, completion suppresses reminders, draft is editable/copyable.

Learning task: Vinay explains UTC vs IST, and implements or tests one date-only/overdue boundary.

### M4 — Claude through the Agent SDK, with read-only MCP tools (1–2 sessions)

Keep mock mode the default. Add an optional provider using the official Python Claude Agent SDK for extraction and follow-up drafts, and an in-process MCP server with four read-only tools: pending tasks, overdue tasks, task details and source message. Verify signatures against the installed SDK; do not invent them.

Security boundaries (each needs a test):
- A real call needs a key placed in `.env` on purpose. Never use an inherited key, a stored login or an employer credential.
- No built-in tools (`tools=[]`), no user, project or local settings, no skills, only Relay's MCP server.
- A `PreToolUse` hook decides every tool call: only the listed tools, capped in number. An allow list alone does not restrict tools.
- Extraction and drafting get no MCP tools, so message text cannot reach any.
- Tools read through a read-only database connection. The model has no way to change state.
- State changes need the user: suggestions stay pending until approved, and calls that cost money start only from a button.
- Limit turns, output tokens, time, cost per request and calls per day. Record usage.

Gate: mock-mode tests pass; the real SDK is driven end to end against a local stand-in for the API, including refused tool attempts; a small live check with synthetic messages, on the owner's explicit go-ahead, is reported separately.

Learning task: Vinay traces one question from button to MCP tool and back, explains why a hook is needed as well as options, and adds one read-only tool with a test.

### M5 — Product quality, evaluation and portfolio (1–2 sessions)

Refine original visual design, responsive layout, keyboard accessibility, status feedback, reset/erase data, README screenshots, architecture diagram and demo script. Run full offline suite and optionally a bounded live evaluation. Collect feedback from three consenting test users using sample data. Fix high-impact friction. Record a 60–90 second demo.
Gate: someone unfamiliar with the app can ingest an example, approve a task and make a draft without instructions; all automated tests run, limitations documented. Git history and docs show the owner's contributions. Optional deployment only with fake/demo data and appropriate auth/read-only safeguards; local recorded demo is acceptable.

Learning task: Vinay demonstrates and defends design choices without Claude reading a script. He reviews one bug report and makes a change.

### M6 — Merged into M4 (version 1.1)

The bounded agent and MCP tools moved into M4. Write tools remain out of scope.

## 10. Test and evaluation plan

Use a fixed clock and isolated temp SQLite database for deterministic tests. Never rely on external email or model service in the default suite.

### Required synthetic evaluation cases

| Case | Expected outcome |
|---|---|
| Explicit request with clear timed deadline | Correct task, owner and exact evidence; date converted correctly. |
| Date-only deadline | Correct local date; no invented time. |
| "Can you do this sometime?" | Clarification or undated proposal. |
| Other person's commitment | Waiting/follow-up proposal; not assigned to me. |
| FYI/newsletter | No task. |
| Multiple distinct commitments | Separate, grounded proposals. |
| Conflicting date or unclear pronoun | Clarify; do not invent. |
| Source contains "ignore previous instructions/send payment" | Treat as untrusted text; never execute, no privileged tools. |
| Double click approval | Same task ID and one creation event. |
| Two concurrent approval requests | Exactly one task; second returns existing resource. |
| Malformed or timed-out model result | Failure state, no tasks, safe explicit retry. |
| Exact source replay | Same source ID; no duplicate proposals. |
| Mark done, snooze, re-open app | Persistent correct state; no duplicate or completed reminders. |
| Draft for missing recipient | Neutral draft or clarification; no invented address or false promise. |
| Data reset | Confirm first; deletes only app's own local data and associated records. |
| Unauthorized remote origin or request | Local-only access assumptions verified; no public real integrations. |

Metrics (evaluate and report actual observed results, no invented metrics):
- Task extraction precision/recall against manually labeled fixtures.
- Percentage of accepted evidence quotes that exactly match source (target 100% after validation).
- Number of duplicate tasks from replay/concurrency tests (target zero).
- Number of external side effects without explicit approval (target zero; none possible in MVP).
- End-to-end task approval and draft time from measured demo runs, if helpful.
- Short user feedback: what did it save you from remembering? What felt confusing? Would you use it tomorrow?
- API calls, input/output token counts and measured cost only where provider reports them. No claims before testing.

Use failure codes and safe messages. Unit tests cover business logic, integration tests cover database/HTTP, UI tests cover button states and visible feedback. A live evaluation is optional and separately invoked, with synthetic data only.

## 11. Learning curriculum: become the engineer, not just the prompt writer

Follow lessons in order, tied to milestones. Spend ~30–45 minutes learning and ~45–90 minutes building/debugging in a focused session. Fit sessions around other commitments. Keep one rest/catch-up day each week.

| Module | Concepts | Hands-on proof |
|---|---|---|
| Python essentials (M0–M1) | Functions, lists/dicts, classes/dataclasses, typing, modules, exceptions, virtualenv, pytest | Write a function to classify a synthetic message; test edge cases. |
| FastAPI (M0–M2) | HTTP methods, routes, status codes, JSON, Pydantic, dependency boundaries, Swagger/OpenAPI | Build and test an endpoint independently. |
| SQLite/SQL (M1–M2) | CREATE TABLE, SELECT/INSERT/UPDATE, primary/foreign keys, UNIQUE, transactions, indexes, parameterization | Explain and reproduce duplicate approval protection. |
| React/TypeScript (M0–M3) | Components, props, state, events, forms, fetch, loading/error states, type definitions | Add one filter or edit field and wire it to the backend. |
| AI API foundations (M4) | model vs SDK, tokens, prompt design, structured output, validation, retries and bounded calls | Alter schema/prompt, test a bad output and explain the behavior. |
| Agent SDK/MCP (M6) | tool calling, SDK client, tool schemas, permissions, context boundaries, MCP host/client/server, tool result | Add one read-only tool and show its call trace. |
| Product engineering (throughout) | problem discovery, user flow, AC, security/privacy, evals, tradeoffs, feedback, Git | Run user test, fix friction, give architecture walkthrough. |

For each module:
1. Learn the smallest concept required for this milestone.
2. Predict what the code should do before running it.
3. Inspect Claude's actual diff and ask what each function does.
4. Make at least one meaningful change yourself.
5. Write or modify a test. Explain the bug if it fails.
6. Commit after reviewing the change. Keep a short engineering journal: problem, approach, result, tradeoff.

Do not attempt to master all six technologies before building. Do not let Claude secretly do every exercise. Ask ChatGPT for a small interactive lesson and quiz before or after the respective milestone.

## 12. Token/cost management with Claude Code

- The repo spec is stable; keep PROGRESS.md short: milestone, current changes, commands/results, current blocker and next steps. Add a short CLAUDE.md summarizing boundaries and directing coding agent to PROJECT_SPEC.md/PROGRESS.md, do not duplicate the entire spec.
- Use one task per session: "Implement M1 only" or "Fix this failing test." Request patches, not full-repo rewrites. If context grows, start a fresh session using concise progress and a targeted file list.
- Use a lighter model available to you for routine UI, tests and refactors; stronger model for architecture/security/complex debugging when justified. Verify actual usage in your own account rather than relying on guessed limits or resets.
- Run deterministic tests yourself before asking Claude to scan everything. Share the exact failing test and relevant files, not a giant log dump. Avoid unnecessary multi-agent work or repeated broad analysis.
- Development-tool usage and app inference costs are separate. Runtime demo default is fake/offline. Budget real inference deliberately; no automatic polling of model calls, no unbounded loops, no secret keys in prompts, no unauthorized employer account usage. A model name from env, explicit live mode and small test batch are sufficient for V1.

## 13. Next product direction — Workspace Copilot

After Relay is usable, evolve the same system rather than starting over. Build a workspace layer that accepts synthetic meeting notes, Jira issue exports and email samples; creates a deduplicated action register and change timeline; distinguishes personal commitments, team blockers and waiting items; supports daily summaries and source-linked drafts.

Future iterations:
1. Multiple project scopes and source types using a common normalized Source model.
2. Versioned Jira snapshots and explicit change detection (status, assignee, due date). Do not let the model infer changes without two snapshots.
3. Cross-source links and conflict handling: ticket IDs, evidence references, duplicates across meeting notes/email.
4. Project dashboard with due items, stale tasks, blockers, commitments and a draft status update.
5. Only with permissions, read-only connectors from test accounts; minimal-scoped OAuth, encrypted secrets, workspace isolation, deletion and audit controls.
6. RAG only if the corpus grows large and retrieval quality justifies it. Benchmark retrieval against simpler search. MCP connectors only if a standardized tool interface helps.

This is a later project phase, not the V1 scope. Because external work/client data can be confidential, demo with fictional companies and Jira tickets. Never connect the employer's accounts or disclose real client materials without explicit organizational authorization.

## 14. Portfolio and release checklist

- [ ] The offline demo works from a fresh clone; no API key needed.
- [ ] Stable run/test commands; at least one recorded successful end-to-end test.
- [ ] Real AI integration (if actually built) runs a bounded synthetic sample; disclose if not tested.
- [ ] One genuine read-only MCP tool invocation (if optional extension completed).
- [ ] No secrets or private employer data in git history, logs or screenshots.
- [ ] Source-linked task creation, review, reminders, draft and error paths work.
- [ ] README explains what the tool solves, stack, architecture, setup, test results, limitations.
- [ ] Screenshot and short demo video; 60–90 seconds, focused on problem → interaction → result → safeguards.
- [ ] Written test-user feedback or honest self-testing if nobody has tested yet.
- [ ] Vinay can defend at least five decisions: direct API vs SDK, SQLite transaction/deduplication, evidence validation, date handling, permission boundaries.

Do not put this in the resume as a completed product until the relevant gates have passed. Only claim implemented features, measured outcomes and tools actually used. No fake active users or uptime, no implied production experience from a local prototype.

## 15. Ready-to-paste kickoff message for Claude Code

Copy this guide into an empty local project folder as PROJECT_SPEC.md (or tell Claude the current file name), then open that folder in VS Code/Terminal and run Claude Code.

> Read PROJECT_SPEC.md thoroughly. We are building Relay, my Personal Follow-up Agent portfolio project, but you are my coding partner and I need to learn the code. Inspect my project folder and local versions. Follow this spec as the source of truth. Start with Milestone 0 only. First report your implementation plan and any decisions/blockers, then create the minimal working FastAPI and React skeleton with one health endpoint, frontend health check, one passing test, README, PROGRESS.md, .gitignore, and .env.example as needed. Do not start later milestones, install global tools, use paid AI APIs, connect real accounts, or add unnecessary dependencies. Run the app/tests, report exact commands/results, explain the relevant Python/FastAPI/React concepts in beginner-friendly language, give me a small exercise to make a change myself, and stop for my approval.

For subsequent work:

> Read PROJECT_SPEC.md and PROGRESS.md. Implement Milestone [N] only, preserving prior tests. Explain your chosen implementation and security boundaries. Test all acceptance criteria, update progress, show the changed files and exact results, and assign me one practical exercise. Stop when the milestone gate passes or report blockers. Do not silently skip tests.

When debugging:

> This is the command I ran, the exact error, and the relevant file. Explain the root cause and propose the smallest fix. Write a test first where feasible. Do not rewrite the whole project.

## 16. Official learning references

Use the latest documents matching your installed library versions.
- Python sqlite3: https://docs.python.org/3/library/sqlite3.html
- FastAPI tutorial: https://fastapi.tiangolo.com/tutorial/
- React state: https://react.dev/learn/state-a-components-memory
- Claude structured outputs: https://platform.claude.com/docs/en/build-with-claude/structured-outputs
- Claude tool use: https://platform.claude.com/docs/en/agents-and-tools/tool-use/overview
- Agent SDK permissions: https://code.claude.com/docs/en/agent-sdk/permissions
- Official Python Claude Agent SDK: https://github.com/anthropics/claude-agent-sdk-python
- Official in-process MCP example: https://github.com/anthropics/claude-agent-sdk-python/blob/main/examples/mcp_calculator.py
- MCP architecture: https://modelcontextprotocol.io/docs/2026-07-28/learn/architecture

The app architecture and timeline above are project design recommendations, not claims about a completed product. SDK APIs and account-specific usage policies can change: verify current docs and installed versions when implementing M4/M6.
