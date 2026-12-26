import { useState } from "react";
import { api } from "../api";
import { useAction, useApp, useUsesAI } from "../state";
import type { Draft, TaskDetail } from "../types";
import { Field } from "./common";

export function Drafts({ task }: { task: TaskDetail }) {
  const { notify } = useApp();
  const { busy, run } = useAction();
  const usesAI = useUsesAI();
  const [latest, ...earlier] = task.drafts;
  if (task.status === "done" && !latest) return null;

  const create = () =>
    run(async () => {
      await api.createDraft(task.id);
      notify("Draft ready to edit");
    });

  return (
    <section className="card" aria-label="Follow-up draft">
      <div className="detail-head">
        <h2>Follow-up draft</h2>
        {task.status !== "done" && (
          <button disabled={busy} onClick={create}>
            {busy ? "Writing…" : latest ? "Write another" : "Write a draft"}
          </button>
        )}
      </div>
      <p className="muted small">
        Relay never sends anything. Edit the draft, copy it, and send it yourself.
        {usesAI && " Writing a draft sends this task and its quote to Claude."}
      </p>
      {latest && <DraftEditor key={latest.id} draft={latest} />}
      {earlier.length > 0 && (
        <details>
          <summary>Earlier drafts ({earlier.length})</summary>
          <div className="stack">
            {earlier.map((draft) => (
              <DraftEditor key={draft.id} draft={draft} />
            ))}
          </div>
        </details>
      )}
    </section>
  );
}

export function DraftEditor({ draft }: { draft: Draft }) {
  const { busy, run } = useAction();
  const [subject, setSubject] = useState(draft.subject);
  const [body, setBody] = useState(draft.body);
  const [copyResult, setCopyResult] = useState<"copied" | "failed" | null>(null);
  const changed = subject !== draft.subject || body !== draft.body;

  const save = () =>
    run(async () => {
      await api.editDraft(draft.id, subject, body);
    });
  const copy = () =>
    run(async () => {
      if (changed) await api.editDraft(draft.id, subject, body);
      try {
        await navigator.clipboard.writeText(`Subject: ${subject}\n\n${body}`);
      } catch {
        setCopyResult("failed"); // never claim a copy that did not happen
        return;
      }
      setCopyResult("copied");
      await api.markCopied(draft.id);
    });
  const edit = (change: () => void) => {
    change();
    setCopyResult(null);
  };

  return (
    <div className="stack">
      <Field label="Subject">
        <input
          maxLength={200}
          value={subject}
          onChange={(e) => edit(() => setSubject(e.target.value))}
        />
      </Field>
      <Field label="Message">
        <textarea
          rows={10}
          maxLength={5000}
          value={body}
          onChange={(e) => edit(() => setBody(e.target.value))}
        />
      </Field>
      <div className="actions">
        <button className="primary" disabled={busy} onClick={copy}>
          Copy draft
        </button>
        <button disabled={busy || !changed} onClick={save}>
          {changed ? "Save changes" : "Saved"}
        </button>
        <span role="status">
          {copyResult === "copied" && "Copied. It has not been sent."}
          {copyResult === "failed" && (
            <span className="late">
              Your browser blocked copying. Select the text above and copy it yourself.
            </span>
          )}
        </span>
      </div>
    </div>
  );
}
