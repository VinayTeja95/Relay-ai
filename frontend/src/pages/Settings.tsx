import { useState } from "react";
import { api } from "../api";
import { Field, Loading, PageHeader } from "../components/common";
import { BROWSER_TIMEZONE, TimezoneInput } from "../components/TimezoneInput";
import { useAction, useApp, useData } from "../state";
import type { WorkspaceSettings } from "../types";
import { LoadSamplesButton } from "./Inbox";

export function Settings() {
  const { data: settings, error } = useData("settings", api.settings);
  return (
    <>
      <PageHeader title="Settings" intro="How Relay works on this computer." />
      {settings ? <SettingsForm settings={settings} /> : <Loading error={error} />}
    </>
  );
}

function SettingsForm({ settings }: { settings: WorkspaceSettings }) {
  const { notify } = useApp();
  const { busy, run } = useAction();
  const saved = settings.timezone ?? BROWSER_TIMEZONE;
  const [timezone, setTimezone] = useState(saved);
  const [confirming, setConfirming] = useState(false);

  return (
    <div className="settings">
      <section className="card">
        <h2>How suggestions are made</h2>
        <p>
          {settings.provider_is_ai
            ? "Claude, through the Claude Agent SDK. A message is sent to Anthropic only when you choose to analyze it, and a task only when you ask for a draft or a question. Sample messages loaded here are not sent. Claude can read your tasks but cannot change anything."
            : "Demo mode (mock provider). Relay recognises its built-in sample messages and returns answers written in advance. No AI is used, and nothing leaves this computer."}
        </p>
        {settings.local_mode && (
          <div className="actions">
            <LoadSamplesButton />
          </div>
        )}
      </section>
      {settings.provider_is_ai && <UsageCard />}
      <section className="card">
        <h2>Timezone</h2>
        <form
          className="stack"
          onSubmit={(event) => {
            event.preventDefault();
            run(async () => {
              await api.setTimezone(timezone);
              notify("Timezone saved");
            });
          }}
        >
          <Field label="Used for new messages">
            <TimezoneInput value={timezone} onChange={setTimezone} />
          </Field>
          <p className="muted small">Existing messages and tasks keep their own timezone.</p>
          <div className="actions">
            <button disabled={busy || timezone === saved}>Save timezone</button>
          </div>
        </form>
      </section>
      {settings.local_mode && (
        <section className="card">
          <h2>Erase everything</h2>
          <p>
            Deletes every message, suggestion, task, draft and activity entry on this computer, and
            your settings. This can't be undone. The count of Claude calls, which holds no message
            text, is kept.
          </p>
          {confirming ? (
            <div className="actions" role="alert">
              <button
                className="danger"
                disabled={busy}
                onClick={() =>
                  run(async () => {
                    await api.erase();
                    setConfirming(false);
                    notify("Everything was erased");
                  })
                }
              >
                Yes, erase everything
              </button>
              <button onClick={() => setConfirming(false)}>Keep my data</button>
            </div>
          ) : (
            <div className="actions">
              <button className="danger" onClick={() => setConfirming(true)}>
                Erase everything…
              </button>
            </div>
          )}
        </section>
      )}
    </div>
  );
}

function UsageCard() {
  const { data, error } = useData("usage", api.usage);
  if (!data) return <Loading error={error} />;
  return (
    <section className="card">
      <h2>Claude usage</h2>
      <dl className="facts">
        <div>
          <dt>Model</dt>
          <dd>{data.model}</dd>
        </div>
        <div>
          <dt>Calls today</dt>
          <dd>
            {data.calls_today} of {data.daily_limit}
          </dd>
        </div>
        <div>
          <dt>All calls</dt>
          <dd>{data.total_calls}</dd>
        </div>
        <div>
          <dt>Tokens in / out</dt>
          <dd>
            {data.input_tokens.toLocaleString()} / {data.output_tokens.toLocaleString()}
          </dd>
        </div>
        <div>
          <dt>Estimated cost</dt>
          <dd>${data.cost_usd.toFixed(4)}</dd>
        </div>
      </dl>
      <p className="muted small">
        The cost is an estimate from the SDK. Your Anthropic Console shows what is billed.
      </p>
    </section>
  );
}
