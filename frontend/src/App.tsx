import { useEffect } from "react";
import { api } from "./api";
import { DemoClock } from "./components/DemoClock";
import { Icon, type IconName } from "./components/Icon";
import { Activity } from "./pages/Activity";
import { Attention } from "./pages/Attention";
import { Inbox } from "./pages/Inbox";
import { NewSource } from "./pages/NewSource";
import { Settings } from "./pages/Settings";
import { Tasks } from "./pages/Tasks";
import { AppProvider, useApp, useData, useRoute } from "./state";
import "./styles.css";

const PAGES = [
  ["attention", "Attention"],
  ["inbox", "Inbox"],
  ["tasks", "Tasks"],
  ["activity", "Activity"],
  ["settings", "Settings"],
] as const;

export function App() {
  return (
    <AppProvider>
      <Shell />
    </AppProvider>
  );
}

function Shell() {
  const [requested, id] = useRoute();
  const page = PAGES.find(([key]) => key === requested)?.[0] ?? "attention";
  const { refresh } = useApp();
  const settings = useData("settings", api.settings);
  const attention = useData("attention", api.attention).data;
  const counts: Record<string, number | undefined> = {
    attention: attention && attention.reminders.length + attention.overdue.length + attention.today.length,
    inbox: attention?.to_review.length,
  };
  const label = PAGES.find(([key]) => key === page)![1];
  useEffect(() => {
    document.title = `${label} · Relay`;
  }, [label]);

  return (
    <div className="shell">
      <aside>
        <a className="brand" href="#/attention">
          <Icon name="logo" />
          Relay
        </a>
        <nav aria-label="Main">
          {PAGES.map(([key, text]) => (
            <a key={key} href={`#/${key}`} aria-current={key === page ? "page" : undefined}>
              <Icon name={key as IconName} />
              <span>{text}</span>
              {counts[key] ? <span className="count">{counts[key]}</span> : null}
            </a>
          ))}
        </nav>
        {settings.data && !settings.data.provider_is_ai && (
          <p className="mode">Demo mode: mock provider. Answers are pre-written, not from an AI.</p>
        )}
      </aside>
      <main>
        {settings.data?.demo_clock && <DemoClock now={settings.data.now} />}
        {settings.error && (
          <div className="notice error banner" role="alert">
            <p>{settings.error}</p>
            <button onClick={refresh}>Try again</button>
          </div>
        )}
        <Page page={page} id={id} />
      </main>
    </div>
  );
}

function Page({ page, id }: { page: string; id?: string }) {
  switch (page) {
    case "tasks":
      return <Tasks selectedId={id} />;
    case "activity":
      return <Activity />;
    case "settings":
      return <Settings />;
    case "inbox":
      return id === "new" ? <NewSource /> : <Inbox selectedId={id} />;
    default:
      return <Attention />;
  }
}
