# Progress

**Current state (26 Dec 2026):** MVP polished and documented. M0-M3 complete. M4 built on the Claude Agent SDK and tested against a local stand-in; **no call to the real Claude API has been made**, as there is no authorized key. Published at https://github.com/VinayTeja95/Relay-ai. See [PROJECT_HANDOVER.md](PROJECT_HANDOVER.md).

| Milestone | Gate | Result |
|---|---|---|
| M0 Setup | UI shows the API's health response; test passes | Passed |
| M1 Sources and extraction | Sample gives correct pending suggestions with quotes; survives restart; no tasks created | Passed |
| M2 Approval and tasks | One approval makes exactly one task; complete, reload, still correct | Passed |
| M3 Reminders and drafts | With a controlled clock: reminder appears, snooze hides it, completing stops it; draft can be edited and copied | Passed |
| M4 Claude Agent SDK + MCP | Mock tests pass; real SDK end to end with refused tools; small live check | First two passed. **Live check not run** |

From M5, done early: erase data, activity retry, mobile layout, demo script. Not done: test users, recorded video, accessibility audit.

## Test evidence

| Check | Result |
|---|---|
| `cd backend && .venv/bin/pytest -q` | 114 passed (13 of them drive the real Agent SDK against the stand-in) |
| `npm --prefix frontend test` | 9 passed |
| `npm --prefix frontend run build` | Type-check and build succeed |
| Coverage (temporary tools) | Backend 97% (branch mode); frontend 32% of lines |
| Headless Chrome, mock mode, 22-step workflow incl. empty, error, offline and five screen widths | Passed, no console errors. One-off script, not in the repo |
| Headless Chrome, Claude mode on the stand-in (before the redesign): analyze, approve, ask, usage | Passed, no console errors |

Verified with the stand-in: only `StructuredOutput` is offered for extraction and drafts; only the four read tools for questions; `Bash`, `Write`, `WebFetch` and an invented `complete_task` are refused; inherited logins are not sent; errors 401, 429, 529, timeout, turn limit and bad output fail safely.

**Not verified:** real model quality, real error shapes, the cost cap (never reached), refusals, and whether the real model follows the prompts.

Checked against: `claude-agent-sdk` 0.2.205 source, its bundled CLI 2.1.358, and the [permissions](https://code.claude.com/docs/en/agent-sdk/permissions) and [headless](https://code.claude.com/docs/en/headless) docs.

No extraction precision or recall is reported: the mock's answers are the labels.

## Polish pass

- New visual design, Attention counts, navigation icons, phone layout, offline banner, not-found links.
- Four more synthetic samples (nine in all).
- Fixed: long titles overflowing; "Loading" flicker while searching; wrong tab title on unknown addresses; raw ISO dates in the mock summary.

## Differences from the spec

- M0-M3 ran back to back, without stopping for approval, as the owner asked.
- Python 3.15 and pip instead of 3.12 and uv: 3.15 was installed, uv was not.
- Node 26 is in `.tools/` (gitignored), checksum-verified from nodejs.org. Nothing was installed globally.
- `proposals.remind_at` and `tasks.action_kind` were added so a reminder and next step can be edited before approval.
- Added a demo clock and `/api/settings`. The provider is switched in `.env`, not in the app.
- Version 1.1 (owner's decision): Claude Agent SDK replaces the plain Messages API, and M6 is merged into M4. A Gemini plan was considered and dropped before any code.
- `permission_mode` stays `default` with a `PreToolUse` hook deciding every call. `--bare` was not used because it disables hooks.
- Mock mode has a fixed-code "summarize" so the read tools can be shown offline.
- Approving without an owner or date needs `confirm_incomplete: true`.

## Next

1. Live check (owner's go-ahead): put a personal key in `.env`, analyze the nine samples with **Analyze again with Claude**, try one draft and one question, then compare with the labels in `providers/fixtures.py`. Expect well under $1.

## Owner's exercises

- M0: change the health message in `backend/app/main.py` and see it at `/api/health`.
- M1: add an invented message to `providers/fixtures.py`. An existing test checks its quotes automatically.
- M2: require task titles to have at least 3 characters. Write the failing test first.
- M4: add a read-only `list_waiting_tasks` tool and its test.
- M3: explain why `test_date_only_deadline_lasts_the_whole_local_day` turns overdue at 18:30 UTC.
