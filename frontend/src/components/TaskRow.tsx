import { formatDue, ownerName } from "../format";
import type { Task } from "../types";

export function DueText({ task }: { task: Task }) {
  const due = formatDue(task);
  if (!due) return <span className="pill">No due date</span>;
  if (task.is_overdue) return <span className="pill red">Overdue, was due {due}</span>;
  if (task.is_due_today && task.status !== "done")
    return <span className="pill amber">Due today, {due}</span>;
  return <span className="pill">Due {due}</span>;
}

export function TaskRow({ task, selected }: { task: Task; selected?: boolean }) {
  return (
    <a
      href={`#/tasks/${task.id}`}
      className={task.status === "done" ? "done" : undefined}
      aria-current={selected ? "true" : undefined}
    >
      <strong>{task.title}</strong>
      <span className="pills">
        <DueText task={task} />
        {task.status === "waiting" && (
          <span className="pill blue">
            Waiting on {task.owner_kind === "other" ? ownerName(task) : "a reply"}
          </span>
        )}
      </span>
    </a>
  );
}
