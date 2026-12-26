import { useState } from "react";
import { api } from "../api";
import { Empty, Loading, PageHeader } from "../components/common";
import { TaskDetail } from "../components/TaskDetail";
import { TaskRow } from "../components/TaskRow";
import { useData } from "../state";
import type { TaskView } from "../types";

const VIEWS: [TaskView, string][] = [
  ["active", "All open"],
  ["today", "Today"],
  ["upcoming", "Upcoming"],
  ["waiting", "Waiting"],
  ["overdue", "Overdue"],
  ["completed", "Completed"],
];

export function Tasks({ selectedId }: { selectedId?: string }) {
  const [view, setView] = useState<TaskView>("active");
  const [search, setSearch] = useState("");
  const { data: tasks, error } = useData(`tasks-${view}-${search}`, () => api.tasks(view, search), true);
  return (
    <>
      <PageHeader title="Tasks" intro="Commitments you have approved." />
      <div className={`split ${selectedId ? "has-selection" : ""}`}>
        <div className="list-column">
          <div className="filters" role="group" aria-label="Filter tasks">
            {VIEWS.map(([key, label]) => (
              <button key={key} aria-pressed={key === view} onClick={() => setView(key)}>
                {label}
              </button>
            ))}
          </div>
          <input
            type="search"
            aria-label="Search task titles"
            placeholder="Search titles"
            value={search}
            onChange={(event) => setSearch(event.target.value)}
          />
          {!tasks ? (
            <Loading error={error} />
          ) : tasks.length === 0 ? (
            <Empty title={search ? "No titles match" : "Nothing here"}>
              {view === "active" && !search && (
                <p>
                  Tasks appear once you approve a suggestion in your <a href="#/inbox">inbox</a>.
                </p>
              )}
            </Empty>
          ) : (
            <nav className="list" aria-label="Tasks">
              {tasks.map((task) => (
                <TaskRow key={task.id} task={task} selected={task.id === selectedId} />
              ))}
            </nav>
          )}
        </div>
        <section className="detail" aria-label="Selected task">
          {selectedId ? (
            <TaskDetail key={selectedId} id={selectedId} />
          ) : (
            tasks && tasks.length > 0 && <p className="muted">Choose a task to see its details.</p>
          )}
        </section>
      </div>
    </>
  );
}
