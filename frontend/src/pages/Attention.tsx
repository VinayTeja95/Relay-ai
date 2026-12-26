import type { ReactNode } from "react";
import { api } from "../api";
import { AskCard } from "../components/AskCard";
import { Empty, Loading, PageHeader } from "../components/common";
import { ReminderControls } from "../components/ReminderControls";
import { ReviewCard } from "../components/ReviewCard";
import { TaskRow } from "../components/TaskRow";
import { useData } from "../state";
import type { Task } from "../types";
import { LoadSamplesButton } from "./Inbox";

const REVIEW_LIMIT = 3;

export function Attention() {
  const { data, error } = useData("attention", api.attention);
  const { data: sources } = useData("sources", api.sources);
  if (!data || !sources) return <Loading error={error} />;

  const { reminders, overdue, today, waiting, to_review: toReview } = data;
  const nothing = Object.values(data).every((group) => group.length === 0);

  return (
    <>
      <PageHeader title="Attention" intro="What needs you now, and what is waiting for review.">
        <a className="button" href="#/inbox/new">
          Add a message
        </a>
      </PageHeader>
      {sources.length > 0 && (
        <div className="tiles">
          <Tile id="group-overdue" label="Overdue" count={overdue.length} tone="red" />
          <Tile id="group-today" label="Due today" count={today.length} tone="amber" />
          <Tile id="group-review" label="To review" count={toReview.length} tone="green" />
          <Tile id="group-waiting" label="Waiting on others" count={waiting.length} tone="blue" />
        </div>
      )}
      {nothing &&
        (sources.length === 0 ? (
          <Empty title="Find the promises in your messages">
            <p>
              Paste an email, chat or meeting note. Relay suggests who owes what and by when, shows
              the exact words it relied on, and waits for you to approve.
            </p>
            <div className="actions">
              <a className="button primary" href="#/inbox/new">
                Add a message
              </a>
              <LoadSamplesButton />
            </div>
          </Empty>
        ) : (
          <Empty title="Nothing needs you right now">
            <p>
              See everything you have planned in <a href="#/tasks">Tasks</a>.
            </p>
          </Empty>
        ))}
      {reminders.length > 0 && (
        <Group title="Reminders">
          <div className="stack">
            {reminders.map((task) => (
              <article className="card" key={task.id}>
                <div className="list plain">
                  <TaskRow task={task} />
                </div>
                <ReminderControls task={task} />
              </article>
            ))}
          </div>
        </Group>
      )}
      <TaskGroup id="group-overdue" title="Overdue" tasks={overdue} />
      <TaskGroup id="group-today" title="Today" tasks={today} />
      {toReview.length > 0 && (
        <Group id="group-review" title={`To review (${toReview.length})`}>
          <div className="stack">
            {toReview.slice(0, REVIEW_LIMIT).map((proposal) => (
              <ReviewCard key={proposal.id} proposal={proposal} showSource />
            ))}
            {toReview.length > REVIEW_LIMIT && (
              <p className="muted">
                {toReview.length - REVIEW_LIMIT} more will appear here as you go, or{" "}
                <a href="#/inbox">review them by message</a>.
              </p>
            )}
          </div>
        </Group>
      )}
      <TaskGroup id="group-waiting" title="Waiting on others" tasks={waiting} />
      {sources.length > 0 && <AskCard />}
    </>
  );
}

/** A count that jumps to its section. */
function Tile({ id, label, count, tone }: { id: string; label: string; count: number; tone: string }) {
  return (
    <button
      className={`tile ${count ? tone : "zero"}`}
      disabled={count === 0}
      onClick={() => document.getElementById(id)?.scrollIntoView({ block: "start" })}
    >
      <strong>{count}</strong>
      <span>{label}</span>
    </button>
  );
}

function Group({ id, title, children }: { id?: string; title: string; children: ReactNode }) {
  return (
    <section className="group" id={id}>
      <h2>{title}</h2>
      {children}
    </section>
  );
}

function TaskGroup({ id, title, tasks }: { id: string; title: string; tasks: Task[] }) {
  if (tasks.length === 0) return null;
  return (
    <Group id={id} title={title}>
      <div className="list">
        {tasks.map((task) => (
          <TaskRow key={task.id} task={task} />
        ))}
      </div>
    </Group>
  );
}
