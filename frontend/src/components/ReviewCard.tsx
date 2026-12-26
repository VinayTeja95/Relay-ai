import { useState } from "react";
import { api, ApiError } from "../api";
import { ACTION_LABELS, formatDue, formatInstant, ownerName } from "../format";
import { useAction, useApp } from "../state";
import type { ItemPatch, Proposal } from "../types";
import { ItemForm } from "./ItemForm";

export function ReviewCard({ proposal, showSource }: { proposal: Proposal; showSource?: boolean }) {
  const { notify } = useApp();
  const { busy, run } = useAction();
  const [editing, setEditing] = useState(false);
  const [missing, setMissing] = useState<string | null>(null);

  const approve = (confirmed: boolean) =>
    run(async () => {
      try {
        await api.approve(proposal.id, confirmed);
        notify("Added to your tasks");
      } catch (error) {
        // The server decides what is incomplete; we ask the user and try again.
        if (!(error instanceof ApiError) || error.code !== "needs_confirmation") throw error;
        setMissing(error.message);
      }
    });
  const dismiss = () =>
    run(async () => {
      await api.dismiss(proposal.id);
      notify("Dismissed");
    });
  const save = (patch: ItemPatch) =>
    run(async () => {
      await api.editProposal(proposal.id, patch);
      setEditing(false);
      setMissing(null);
    });

  return (
    <article className="card">
      {!editing && <h3>{proposal.title}</h3>}
      <blockquote>
        <mark>{proposal.evidence_quote}</mark>
      </blockquote>
      {showSource && (
        <p className="muted small">
          From <a href={`#/inbox/${proposal.source_id}`}>{proposal.source_title}</a>,{" "}
          {formatInstant(proposal.source_occurred_at, proposal.timezone)}
        </p>
      )}
      {editing ? (
        <ItemForm item={proposal} busy={busy} onSave={save} onCancel={() => setEditing(false)} />
      ) : (
        <>
          <dl className="facts">
            <div>
              <dt>Owner</dt>
              <dd className={proposal.owner_kind === "unknown" ? "attention" : ""}>
                {ownerName(proposal)}
              </dd>
            </div>
            <div>
              <dt>Due</dt>
              <dd className={formatDue(proposal) ? "" : "attention"}>
                {formatDue(proposal) ?? "Needs clarification"}
              </dd>
            </div>
            <div>
              <dt>Next step</dt>
              <dd>{ACTION_LABELS[proposal.action_kind]}</dd>
            </div>
            {proposal.remind_at && (
              <div>
                <dt>Reminder</dt>
                <dd>{formatInstant(proposal.remind_at, proposal.timezone)}</dd>
              </div>
            )}
          </dl>
          <p className="muted small">{proposal.rationale}</p>
          {proposal.clarification && <p className="notice">{proposal.clarification}</p>}
          {missing ? (
            <div className="confirm" role="alert">
              <p>{missing} Approve it anyway?</p>
              <div className="actions">
                <button className="primary" disabled={busy} onClick={() => approve(true)}>
                  Approve anyway
                </button>
                <button onClick={() => setEditing(true)}>Edit first</button>
              </div>
            </div>
          ) : (
            <div className="actions">
              <button className="primary" disabled={busy} onClick={() => approve(false)}>
                Approve
              </button>
              <button disabled={busy} onClick={() => setEditing(true)}>
                Edit
              </button>
              <button disabled={busy} onClick={dismiss}>
                Dismiss
              </button>
            </div>
          )}
        </>
      )}
    </article>
  );
}
