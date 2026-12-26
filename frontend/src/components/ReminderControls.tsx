import { useState } from "react";
import { api } from "../api";
import { formatInstant, toLocalInput, tomorrowMorning } from "../format";
import { useAction, useApp } from "../state";
import type { Task } from "../types";

export function ReminderControls({ task }: { task: Task }) {
  const { notify } = useApp();
  const { busy, run } = useAction();
  const [custom, setCustom] = useState<string | null>(null);

  // "Now" comes from the server, so snoozing also works with the demo clock.
  const snooze = (pickTime: (now: string) => string) =>
    run(async () => {
      const { now } = await api.settings();
      const updated = await api.snooze(task.id, pickTime(now));
      notify(`Snoozed until ${formatInstant(updated.remind_at!, updated.timezone)}`);
    });
  const inOneHour = (now: string) => new Date(Date.parse(now) + 3_600_000).toISOString();
  const acknowledge = () =>
    run(async () => {
      await api.acknowledge(task.id);
      notify("Reminder marked as seen");
    });

  return (
    <div className="reminder">
      <p>
        <strong>Reminder</strong> set for {formatInstant(task.remind_at!, task.timezone)}
      </p>
      <div className="actions">
        <button disabled={busy} onClick={acknowledge}>
          Got it
        </button>
        <button disabled={busy} onClick={() => snooze(inOneHour)}>
          Snooze 1 hour
        </button>
        <button
          disabled={busy}
          onClick={() => snooze((now) => tomorrowMorning(now, task.timezone))}
        >
          Tomorrow, 9 am
        </button>
        {custom === null && (
          <button onClick={() => setCustom(toLocalInput(task.remind_at!, task.timezone))}>
            Pick a time
          </button>
        )}
      </div>
      {custom !== null && (
        <form
          onSubmit={(event) => {
            event.preventDefault();
            snooze(() => custom);
          }}
        >
          <input
            required
            type="datetime-local"
            aria-label={`Snooze until, in ${task.timezone}`}
            value={custom}
            onChange={(event) => setCustom(event.target.value)}
          />
          <button disabled={busy}>Snooze</button>
        </form>
      )}
    </div>
  );
}
