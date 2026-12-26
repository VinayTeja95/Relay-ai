import type { ActionKind, Deadline, OwnerKind } from "./types";

const DAY: Intl.DateTimeFormatOptions = { weekday: "short", day: "numeric", month: "short" };
const CLOCK: Intl.DateTimeFormatOptions = { hour: "numeric", minute: "2-digit" };

export function formatInstant(iso: string, timezone: string): string {
  const options = { ...DAY, ...CLOCK, timeZone: timezone };
  return new Intl.DateTimeFormat("en-GB", { ...options, hour12: true }).format(new Date(iso));
}

/** A date with no time. Formatted in UTC so it can never slip to the day before or after. */
export function formatDate(date: string): string {
  return new Intl.DateTimeFormat("en-GB", { ...DAY, timeZone: "UTC" }).format(new Date(date));
}

export function formatDue(item: Deadline): string | null {
  if (item.due_at) return formatInstant(item.due_at, item.timezone);
  if (item.due_date_local) return formatDate(item.due_date_local);
  return null;
}

/** The wall-clock time in a timezone, in the format date inputs use: "2026-12-31T17:00". */
export function toLocalInput(iso: string, timezone: string): string {
  const options = { timeZone: timezone, dateStyle: "short", timeStyle: "short" } as const;
  return new Intl.DateTimeFormat("sv-SE", options).format(new Date(iso)).replace(" ", "T");
}

export function tomorrowMorning(nowIso: string, timezone: string): string {
  const day = new Date(toLocalInput(nowIso, timezone).slice(0, 10));
  day.setUTCDate(day.getUTCDate() + 1);
  return `${day.toISOString().slice(0, 10)}T09:00`;
}

export const ACTION_LABELS: Record<ActionKind, string> = {
  send_follow_up: "Send a follow-up",
  complete_task: "Do the task",
  wait_for_response: "Wait for a reply",
  reminder: "Keep as a reminder",
  clarify: "Clarify first",
};

export const KIND_LABELS = { email: "Email", message: "Message", meeting: "Meeting" };

export function ownerName(item: { owner_kind: OwnerKind; owner_label: string | null }): string {
  if (item.owner_kind === "me") return "Me";
  if (item.owner_kind === "other") return item.owner_label ?? "Someone else";
  return "Unclear";
}
