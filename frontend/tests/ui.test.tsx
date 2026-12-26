import { cleanup, fireEvent, render, screen, waitFor } from "@testing-library/react";
import { afterEach, beforeEach, expect, test, vi } from "vitest";
import { AskCard } from "../src/components/AskCard";
import { DraftEditor } from "../src/components/Drafts";
import { HighlightedText } from "../src/components/HighlightedText";
import { ReviewCard } from "../src/components/ReviewCard";
import { formatDate, formatInstant, tomorrowMorning } from "../src/format";
import { AppProvider } from "../src/state";
import type { Proposal } from "../src/types";

const proposal: Proposal = {
  id: "p1", source_id: "s1", source_title: "Sync", source_kind: "meeting",
  source_occurred_at: "2026-12-28T04:30:00Z", timezone: "Asia/Kolkata", title: "Send summary",
  action_kind: "send_follow_up", owner_kind: "me", owner_label: null, due_at: null,
  due_at_local: null, due_date_local: null, remind_at: null, remind_at_local: null,
  clarification: null, evidence_quote: "send the summary", rationale: "Asked.", status: "pending",
};
const draft = { id: "d1", subject: "Hello", body: "Text", created_at: "2026-12-28T04:30:00Z" };

const fetchMock = vi.fn();
const reply = (status: number, body: unknown) => new Response(JSON.stringify(body), { status });
const calls = () =>
  fetchMock.mock.calls.map(([url, init]) => [init.method, url, JSON.parse(init.body)]);

function mockClipboard(writeText: () => Promise<void>) {
  Object.defineProperty(navigator, "clipboard", { value: { writeText }, configurable: true });
}

beforeEach(() => {
  fetchMock.mockReset();
  vi.stubGlobal("fetch", fetchMock);
});
afterEach(cleanup);

test("a double click on Approve sends one request", async () => {
  let finish = (_: Response) => {};
  fetchMock.mockReturnValue(new Promise<Response>((resolve) => (finish = resolve)));
  render(<ReviewCard proposal={proposal} />, { wrapper: AppProvider });
  const button = screen.getByText("Approve") as HTMLButtonElement;
  fireEvent.click(button);
  fireEvent.click(button);
  expect(button.disabled).toBe(true);
  expect(fetchMock).toHaveBeenCalledTimes(1);
  finish(reply(200, {}));
  await screen.findByText("Added to your tasks");
});

test("an incomplete suggestion is approved only after confirming", async () => {
  fetchMock.mockResolvedValueOnce(
    reply(409, { error: { code: "needs_confirmation", message: "No date." } }),
  );
  fetchMock.mockResolvedValueOnce(reply(200, {}));
  render(<ReviewCard proposal={proposal} />, { wrapper: AppProvider });
  expect(screen.getByText("Needs clarification")).toBeTruthy();
  fireEvent.click(screen.getByText("Approve"));
  fireEvent.click(await screen.findByText("Approve anyway"));
  await screen.findByText("Added to your tasks");
  expect(calls().map(([, , body]) => body.confirm_incomplete)).toEqual([false, true]);
});

test("a server failure is shown and the button works again", async () => {
  fetchMock.mockRejectedValue(new TypeError("network"));
  render(<ReviewCard proposal={proposal} />, { wrapper: AppProvider });
  fireEvent.click(screen.getByText("Approve"));
  await screen.findByText(/not reachable/);
  expect((screen.getByText("Approve") as HTMLButtonElement).disabled).toBe(false);
});

test("copy saves edits first, then reports success", async () => {
  mockClipboard(() => Promise.resolve());
  fetchMock.mockImplementation(() => Promise.resolve(reply(200, draft)));
  render(<DraftEditor draft={draft} />, { wrapper: AppProvider });
  fireEvent.change(screen.getByLabelText("Message"), { target: { value: "Edited" } });
  fireEvent.click(screen.getByText("Copy draft"));
  await screen.findByText("Copied. It has not been sent.");
  await waitFor(() => expect(fetchMock).toHaveBeenCalledTimes(2));
  expect(calls()).toEqual([
    ["PATCH", "/api/drafts/d1", { subject: "Hello", body: "Edited" }],
    ["POST", "/api/drafts/d1/mark-copied", {}],
  ]);
});

test("a blocked clipboard is never reported as copied", async () => {
  mockClipboard(() => Promise.reject(new Error("denied")));
  render(<DraftEditor draft={draft} />, { wrapper: AppProvider });
  fireEvent.click(screen.getByText("Copy draft"));
  await screen.findByText(/copy it yourself/);
  expect(screen.queryByText(/^Copied/)).toBeNull();
  expect(fetchMock).not.toHaveBeenCalled();
});

test("highlighting keeps the text intact, even when quotes overlap or are missing", () => {
  const text = "one two three four";
  const { container } = render(
    <HighlightedText text={text} quotes={["two three", "three four", "absent"]} />,
  );
  expect(container.textContent).toBe(text);
  expect([...container.querySelectorAll("mark")].map((m) => m.textContent)).toEqual([
    "two three",
    " four",
  ]);
});

test("dates are shown in the item's timezone and date-only values never shift", () => {
  expect(formatInstant("2026-12-31T20:00:00Z", "Asia/Kolkata")).toContain("1 Jan");
  expect(formatDate("2026-12-29")).toContain("29 Dec");
  expect(tomorrowMorning("2026-12-31T20:00:00Z", "Asia/Kolkata")).toBe("2027-01-02T09:00");
});

test("mock mode offers one summary button and labels the answer as not AI", async () => {
  fetchMock.mockImplementation((url: string) =>
    Promise.resolve(
      url === "/api/settings"
        ? reply(200, { provider_is_ai: false })
        : reply(200, { answer: "Overdue (0)", tool_calls: ["list_overdue_tasks"], from_ai: false }),
    ),
  );
  render(<AskCard />, { wrapper: AppProvider });
  fireEvent.click(await screen.findByText("Summarize what needs attention"));
  await screen.findByText("Overdue (0)");
  expect(screen.queryByRole("textbox")).toBeNull();
  expect(screen.getByText(/Put together by fixed code/)).toBeTruthy();
  expect(screen.getByText(/list_overdue_tasks/)).toBeTruthy();
});

test("Claude mode sends the typed question only when asked", async () => {
  fetchMock.mockImplementation((url: string) =>
    Promise.resolve(
      url === "/api/settings"
        ? reply(200, { provider_is_ai: true })
        : reply(200, { answer: "The summary.", tool_calls: [], from_ai: true }),
    ),
  );
  render(<AskCard />, { wrapper: AppProvider });
  const input = await screen.findByLabelText("Your question");
  fireEvent.change(input, { target: { value: "What is late?" } });
  expect(fetchMock.mock.calls.every(([url]) => url === "/api/settings")).toBe(true);
  fireEvent.click(screen.getByText("Ask Claude"));
  await screen.findByText("The summary.");
  const sent = fetchMock.mock.calls.filter(([url]) => url === "/api/assistant");
  expect(sent.map(([, init]) => JSON.parse(init.body))).toEqual([{ question: "What is late?" }]);
});
