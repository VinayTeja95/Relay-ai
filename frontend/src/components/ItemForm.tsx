import { useState, type FormEvent } from "react";
import { ACTION_LABELS } from "../format";
import type { ActionKind, ItemPatch, OwnerKind, Proposal, Task } from "../types";
import { Field } from "./common";

type DueKind = "none" | "date" | "time";

/** Edits a proposal or a task. Times are wall-clock values in the item's own timezone. */
export function ItemForm({
  item,
  busy,
  onSave,
  onCancel,
}: {
  item: Proposal | Task;
  busy: boolean;
  onSave: (patch: ItemPatch) => void;
  onCancel: () => void;
}) {
  const [title, setTitle] = useState(item.title);
  const [action, setAction] = useState(item.action_kind);
  const [owner, setOwner] = useState(item.owner_kind);
  const [ownerLabel, setOwnerLabel] = useState(item.owner_label ?? "");
  const [dueKind, setDueKind] = useState<DueKind>(
    item.due_at ? "time" : item.due_date_local ? "date" : "none",
  );
  const [dueDate, setDueDate] = useState(
    item.due_date_local ?? item.due_at_local?.slice(0, 10) ?? "",
  );
  const [dueTime, setDueTime] = useState(item.due_at_local?.slice(11) ?? "");
  const [remindAt, setRemindAt] = useState(item.remind_at_local ?? "");

  function submit(event: FormEvent) {
    event.preventDefault();
    const patch: ItemPatch = {
      title,
      action_kind: action,
      owner_kind: owner,
      owner_label: ownerLabel || null,
      due_at: dueKind === "time" ? `${dueDate}T${dueTime}` : null,
      due_date_local: dueKind === "date" ? dueDate : null,
    };
    // Only send a changed reminder: saving one makes it active again.
    if (remindAt !== (item.remind_at_local ?? "")) patch.remind_at = remindAt || null;
    onSave(patch);
  }

  return (
    <form className="form stack" onSubmit={submit}>
      <Field label="Title">
        <input
          autoFocus
          required
          maxLength={200}
          value={title}
          onChange={(e) => setTitle(e.target.value)}
        />
      </Field>
      <div className="row">
        <Field label="Owner">
          <select value={owner} onChange={(e) => setOwner(e.target.value as OwnerKind)}>
            <option value="me">Me</option>
            <option value="other">Someone else</option>
            <option value="unknown">Unclear</option>
          </select>
        </Field>
        {owner !== "me" && (
          <Field label="Their name (optional)">
            <input
              maxLength={100}
              value={ownerLabel}
              onChange={(e) => setOwnerLabel(e.target.value)}
            />
          </Field>
        )}
        <Field label="Next step">
          <select value={action} onChange={(e) => setAction(e.target.value as ActionKind)}>
            {Object.entries(ACTION_LABELS).map(([value, label]) => (
              <option key={value} value={value}>
                {label}
              </option>
            ))}
          </select>
        </Field>
      </div>
      <div className="row">
        <Field label="Deadline">
          <select value={dueKind} onChange={(e) => setDueKind(e.target.value as DueKind)}>
            <option value="none">No due date</option>
            <option value="date">Due on a day</option>
            <option value="time">Due at a time</option>
          </select>
        </Field>
        {dueKind !== "none" && (
          <Field label="Due date">
            <input
              required
              type="date"
              value={dueDate}
              onChange={(e) => setDueDate(e.target.value)}
            />
          </Field>
        )}
        {dueKind === "time" && (
          <Field label="Due time">
            <input
              required
              type="time"
              value={dueTime}
              onChange={(e) => setDueTime(e.target.value)}
            />
          </Field>
        )}
      </div>
      {!("status" in item && item.status === "done") && (
        <Field label="Remind me at (optional, separate from the deadline)">
          <input
            type="datetime-local"
            value={remindAt}
            onChange={(e) => setRemindAt(e.target.value)}
          />
        </Field>
      )}
      <p className="muted small">Times are in {item.timezone}.</p>
      <div className="actions">
        <button className="primary" disabled={busy}>
          Save changes
        </button>
        <button type="button" onClick={onCancel}>
          Cancel
        </button>
      </div>
    </form>
  );
}
