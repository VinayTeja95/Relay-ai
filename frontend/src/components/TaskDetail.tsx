import { useState } from "react";
import { api } from "../api";
import { ACTION_LABELS, formatInstant, ownerName } from "../format";
import { useAction, useApp, useData } from "../state";
import type { TaskStatus } from "../types";
import { Loading } from "./common";
import { Drafts } from "./Drafts";
import { ItemForm } from "./ItemForm";
import { ReminderControls } from "./ReminderControls";
import { DueText } from "./TaskRow";

const STATUS_LABELS: Record<TaskStatus, string> = {
  open: "Open",
  waiting: "Waiting",
  done: "Done",
};

export function TaskDetail({ id }: { id: string }) {
  const { data: task, error } = useData(`task-${id}`, () => api.task(id));
  const { notify } = useApp();
  const { busy, run } = useAction();
  const [editing, setEditing] = useState(false);
  if (!task)
    return (
      <>
        <a className="back" href="#/tasks">
          ← All tasks
        </a>
        <Loading error={error} />
      </>
    );

  const setStatus = (status: TaskStatus, message: string) =>
    run(async () => {
      await api.editTask(id, { status });
      notify(message);
    });

  return (
    <>
      <a className="back" href="#/tasks">
        ← All tasks
      </a>
      <article className="card">
        {editing ? (
          <ItemForm
            item={task}
            busy={busy}
            onCancel={() => setEditing(false)}
            onSave={(patch) =>
              run(async () => {
                await api.editTask(id, patch);
                setEditing(false);
              })
            }
          />
        ) : (
          <>
            <h2>{task.title}</h2>
            <dl className="facts">
              <div>
                <dt>Status</dt>
                <dd>{STATUS_LABELS[task.status]}</dd>
              </div>
              <div>
                <dt>Deadline</dt>
                <dd>
                  <DueText task={task} />
                </dd>
              </div>
              <div>
                <dt>Reminder</dt>
                <dd>
                  {task.remind_at ? formatInstant(task.remind_at, task.timezone) : "None"}
                  {task.remind_at && task.reminder_ack_at && " (seen)"}
                </dd>
              </div>
              <div>
                <dt>Owner</dt>
                <dd>{ownerName(task)}</dd>
              </div>
              <div>
                <dt>Next step</dt>
                <dd>{ACTION_LABELS[task.action_kind]}</dd>
              </div>
            </dl>
            <blockquote>
              <mark>{task.evidence_quote}</mark>
            </blockquote>
            <p className="muted small">
              From <a href={`#/inbox/${task.source_id}`}>{task.source_title}</a>
            </p>
            {task.is_reminder_due && <ReminderControls task={task} />}
            <div className="actions">
              {task.status === "done" ? (
                <button disabled={busy} onClick={() => setStatus("open", "Task reopened")}>
                  Reopen
                </button>
              ) : (
                <>
                  <button
                    className="primary"
                    disabled={busy}
                    onClick={() => setStatus("done", "Task completed")}
                  >
                    Mark done
                  </button>
                  {task.status === "open" ? (
                    <button disabled={busy} onClick={() => setStatus("waiting", "Moved to waiting")}>
                      Mark as waiting
                    </button>
                  ) : (
                    <button disabled={busy} onClick={() => setStatus("open", "No longer waiting")}>
                      Stop waiting
                    </button>
                  )}
                </>
              )}
              <button onClick={() => setEditing(true)}>Edit</button>
            </div>
          </>
        )}
      </article>
      <Drafts task={task} />
    </>
  );
}
