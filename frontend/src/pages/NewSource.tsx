import { useState, type FormEvent } from "react";
import { api } from "../api";
import { Field, Loading, PageHeader } from "../components/common";
import { toLocalInput } from "../format";
import { go, useAction, useApp, useData, useUsesAI } from "../state";
import { BROWSER_TIMEZONE, TimezoneInput } from "../components/TimezoneInput";
import type { NewSource as NewSourceData, SourceKind } from "../types";

const MAX_CHARS = 20_000;

export function NewSource() {
  const { data: settings, error } = useData("settings", api.settings);
  if (!settings) return <Loading error={error} />;
  const timezone = settings.timezone ?? BROWSER_TIMEZONE;
  return <NewSourceForm timezone={timezone} receivedAt={toLocalInput(settings.now, timezone)} />;
}

function NewSourceForm({ timezone, receivedAt }: { timezone: string; receivedAt: string }) {
  const { notify } = useApp();
  const { busy, run } = useAction();
  const usesAI = useUsesAI();
  const samples = useData("samples", api.samples).data ?? [];
  const [form, setForm] = useState<NewSourceData>({
    kind: "email",
    title: "",
    body: "",
    source_occurred_at: receivedAt,
    source_timezone: timezone,
  });
  const change = (part: Partial<NewSourceData>) => setForm({ ...form, ...part });

  function useSample(key: string) {
    const sample = samples.find((item) => item.key === key);
    if (!sample) return;
    setForm({
      kind: sample.kind,
      title: sample.title,
      body: sample.body,
      source_occurred_at: sample.source_occurred_at_local,
      source_timezone: sample.source_timezone,
    });
  }

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      const source = await api.createSource(form);
      go(`inbox/${source.id}`);
      const result = await api.analyze(source.id);
      const count = result.new_proposals.length;
      if (result.run.status === "succeeded" && count > 0) {
        notify(`Found ${count} ${count === 1 ? "suggestion" : "suggestions"} to review`);
      }
    });
  }

  return (
    <>
      <PageHeader title="Add a message" intro="Paste an email, chat or meeting note." />
      <form className="card form" onSubmit={submit}>
        {samples.length > 0 && (
          <Field label="Start from a sample (optional)">
            <select defaultValue="" onChange={(event) => useSample(event.target.value)}>
              <option value="">Choose a made-up message…</option>
              {samples.map((sample) => (
                <option key={sample.key} value={sample.key}>
                  {sample.title}
                </option>
              ))}
            </select>
          </Field>
        )}
        <div className="row">
          <Field label="Type">
            <select
              value={form.kind}
              onChange={(event) => change({ kind: event.target.value as SourceKind })}
            >
              <option value="email">Email</option>
              <option value="message">Message</option>
              <option value="meeting">Meeting notes</option>
            </select>
          </Field>
          <Field label="Title">
            <input
              required
              maxLength={200}
              value={form.title}
              placeholder="Project sync"
              onChange={(event) => change({ title: event.target.value })}
            />
          </Field>
        </div>
        <div className="row">
          <Field label="When it was received or held">
            <input
              required
              type="datetime-local"
              value={form.source_occurred_at}
              onChange={(event) => change({ source_occurred_at: event.target.value })}
            />
          </Field>
          <Field label="Timezone">
            <TimezoneInput
              value={form.source_timezone}
              onChange={(source_timezone) => change({ source_timezone })}
            />
          </Field>
        </div>
        <Field label="Text">
          <textarea
            required
            rows={9}
            maxLength={MAX_CHARS}
            value={form.body}
            placeholder="Paste the message here"
            onChange={(event) => change({ body: event.target.value })}
          />
        </Field>
        <p className="muted small">
          {form.body.length.toLocaleString()} of {MAX_CHARS.toLocaleString()} characters. Words like
          “tomorrow” are read relative to the date above.
        </p>
        <div className="actions">
          <button className="primary" disabled={busy}>
            {busy ? "Analyzing…" : usesAI ? "Save and send to Claude" : "Save and analyze"}
          </button>
          <a className="button" href="#/inbox">
            Cancel
          </a>
        </div>
      </form>
    </>
  );
}
