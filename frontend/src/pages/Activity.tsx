import { useState } from "react";
import { api } from "../api";
import { Empty, Loading, PageHeader } from "../components/common";
import { BROWSER_TIMEZONE } from "../components/TimezoneInput";
import { formatInstant } from "../format";
import { useAction, useApp, useData } from "../state";

const PAGE_SIZE = 50;

const LABELS: Record<string, string> = {
  source_saved: "Message saved",
  analysis_finished: "Message analyzed",
  analysis_failed: "Analysis failed",
  proposal_edited: "Suggestion edited",
  proposal_dismissed: "Suggestion dismissed",
  task_created: "Task created",
  task_edited: "Task edited",
  task_completed: "Task completed",
  task_waiting: "Task moved to waiting",
  task_reopened: "Task set to open",
  reminder_snoozed: "Reminder snoozed",
  reminder_acknowledged: "Reminder marked as seen",
  draft_created: "Draft created",
  draft_failed: "Draft failed",
  draft_edited: "Draft edited",
  draft_copied: "Draft copied",
  assistant_asked: "Question asked about tasks",
};

export function Activity() {
  const [offset, setOffset] = useState(0);
  const { data: items, error } = useData(`activity-${offset}`, () =>
    api.activity(PAGE_SIZE, offset),
  );
  const { notify } = useApp();
  const { busy, run } = useAction();
  const retry = (sourceId: string) =>
    run(async () => {
      const result = await api.analyze(sourceId);
      if (result.run.error_message) notify(result.run.error_message, "error");
      else notify("Analysis finished");
    });

  return (
    <>
      <PageHeader title="Activity" intro="Everything you and Relay have done." />
      {!items ? (
        <Loading error={error} />
      ) : items.length === 0 && offset === 0 ? (
        <Empty title="No activity yet">
          <p>Everything you and Relay do is listed here.</p>
        </Empty>
      ) : (
        <>
          {items.length === 0 && <p className="muted">There is no older activity.</p>}
          <ol className="log">
            {items.map((item) => {
              const page = { source: "inbox", task: "tasks" }[item.entity_type];
              return (
                <li key={item.id}>
                  <time className="muted small" dateTime={item.created_at}>
                    {formatInstant(item.created_at, BROWSER_TIMEZONE)}
                  </time>
                  <span className={item.action.endsWith("_failed") ? "late" : ""}>
                    {LABELS[item.action] ?? item.action}
                  </span>
                  <span>
                    {page ? <a href={`#/${page}/${item.entity_id}`}>{item.title}</a> : item.title}
                  </span>
                  {item.can_retry && item.entity_id && (
                    <button disabled={busy} onClick={() => retry(item.entity_id!)}>
                      Try again
                    </button>
                  )}
                </li>
              );
            })}
          </ol>
          <div className="actions">
            {offset > 0 && <button onClick={() => setOffset(offset - PAGE_SIZE)}>Newer</button>}
            {items.length === PAGE_SIZE && (
              <button onClick={() => setOffset(offset + PAGE_SIZE)}>Older</button>
            )}
          </div>
        </>
      )}
    </>
  );
}
