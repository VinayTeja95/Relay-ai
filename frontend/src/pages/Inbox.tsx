import { api } from "../api";
import { Empty, Loading, PageHeader } from "../components/common";
import { HighlightedText } from "../components/HighlightedText";
import { ReviewCard } from "../components/ReviewCard";
import { formatInstant, KIND_LABELS } from "../format";
import { useAction, useApp, useData, useUsesAI } from "../state";
import type { Source, SourceDetail } from "../types";

export function Inbox({ selectedId }: { selectedId?: string }) {
  const { data: sources, error } = useData("sources", api.sources);
  return (
    <>
      <PageHeader title="Inbox" intro="Messages you saved, and what was found in them.">
        <a className="button primary" href="#/inbox/new">
          Add a message
        </a>
      </PageHeader>
      {!sources ? (
        <Loading error={error} />
      ) : sources.length === 0 ? (
        <Empty title="No messages yet">
          <p>Paste an email, chat or meeting note and Relay will look for commitments in it.</p>
          <LoadSamplesButton />
        </Empty>
      ) : (
        <div className={`split ${selectedId ? "has-selection" : ""}`}>
          <nav className="list" aria-label="Messages">
            {sources.map((source) => (
              <a
                key={source.id}
                href={`#/inbox/${source.id}`}
                aria-current={source.id === selectedId ? "true" : undefined}
              >
                <strong>{source.title}</strong>
                <span className="muted small">
                  {KIND_LABELS[source.kind]},{" "}
                  {formatInstant(source.source_occurred_at, source.source_timezone)}
                </span>
                <SourceState source={source} />
              </a>
            ))}
          </nav>
          <section className="detail" aria-label="Selected message">
            {selectedId ? (
              <SourceView key={selectedId} id={selectedId} />
            ) : (
              <p className="muted">Choose a message to see what Relay found in it.</p>
            )}
          </section>
        </div>
      )}
    </>
  );
}

export function LoadSamplesButton() {
  const { notify } = useApp();
  const { busy, run } = useAction();
  return (
    <button
      disabled={busy}
      onClick={() =>
        run(async () => {
          await api.loadDemo();
          notify("Sample messages loaded");
        })
      }
    >
      {busy ? "Loading…" : "Load sample messages"}
    </button>
  );
}

function SourceState({ source }: { source: Source }) {
  if (!source.latest_run) return <span className="small">Not analyzed</span>;
  if (source.latest_run.status === "failed")
    return <span className="small late">Analysis failed</span>;
  if (source.pending_count > 0)
    return <span className="small attention">{source.pending_count} to review</span>;
  return null;
}

function SourceView({ id }: { id: string }) {
  const { data: source, error } = useData(`source-${id}`, () => api.source(id));
  const { notify } = useApp();
  const { busy, run } = useAction();
  const usesAI = useUsesAI();
  if (!source)
    return (
      <>
        <a className="back" href="#/inbox">
          ← All messages
        </a>
        <Loading error={error} />
      </>
    );

  const analyze = () =>
    run(async () => {
      const result = await api.analyze(source.id);
      if (result.run.status === "failed") return; // the reason is shown on the page
      const count = result.new_proposals.length;
      notify(count ? `Found ${count} new` : "Nothing new found");
    });
  const isRunning = busy || source.latest_run?.status === "running";

  return (
    <>
      <a className="back" href="#/inbox">
        ← All messages
      </a>
      <div className="detail-head">
        <div>
          <h2>{source.title}</h2>
          <p className="muted small">
            {KIND_LABELS[source.kind]},{" "}
            {formatInstant(source.source_occurred_at, source.source_timezone)} (
            {source.source_timezone})
          </p>
        </div>
        <button onClick={analyze} disabled={isRunning}>
          {isRunning
            ? "Analyzing…"
            : (source.latest_run ? "Analyze again" : "Analyze") + (usesAI ? " with Claude" : "")}
        </button>
      </div>
      <HighlightedText
        text={source.body}
        quotes={source.proposals.map((proposal) => proposal.evidence_quote)}
      />
      <Findings source={source} />
    </>
  );
}

function Findings({ source }: { source: SourceDetail }) {
  const run = source.latest_run;
  const pending = source.proposals.filter((proposal) => proposal.status === "pending");
  const decided = source.proposals.length - pending.length;
  return (
    <>
      {run?.status === "failed" && (
        <p className="notice error" role="alert">
          {run.error_message}
        </p>
      )}
      {run?.status === "succeeded" && run.rejected_count > 0 && (
        <p className="notice">
          {run.rejected_count} of the suggestions quoted text that is not in this message, so Relay
          rejected them.
        </p>
      )}
      {run?.status === "succeeded" && source.proposals.length === 0 && (
        <p className="notice">No commitments found in this message.</p>
      )}
      {pending.length > 0 && <h2 className="section">To review</h2>}
      {pending.map((proposal) => (
        <ReviewCard key={proposal.id} proposal={proposal} />
      ))}
      {decided > 0 && (
        <p className="muted small">
          {decided} {decided === 1 ? "suggestion" : "suggestions"} from this message already
          reviewed.
        </p>
      )}
    </>
  );
}
