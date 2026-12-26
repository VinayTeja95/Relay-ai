import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAction, useUsesAI } from "../state";
import type { AssistantAnswer } from "../types";
import { Field } from "./common";

const DEFAULT_QUESTION = "What needs my attention, and why?";

/** Asks about tasks. It can only read; nothing here can change anything. */
export function AskCard() {
  const usesAI = useUsesAI();
  const { busy, run } = useAction();
  const [question, setQuestion] = useState(DEFAULT_QUESTION);
  const [result, setResult] = useState<AssistantAnswer | null>(null);

  function submit(event: FormEvent) {
    event.preventDefault();
    run(async () => {
      setResult(null);
      setResult(await api.ask(question));
    });
  }

  return (
    <section className="card ask" aria-label="Ask about your tasks">
      <h2>Ask about your tasks</h2>
      <form className="stack" onSubmit={submit}>
        {usesAI && (
          <>
            <Field label="Your question">
              <input
                required
                maxLength={500}
                value={question}
                onChange={(event) => setQuestion(event.target.value)}
              />
            </Field>
            <p className="muted small">
              Claude reads only what it needs, using read-only tools. It can't change anything.
            </p>
          </>
        )}
        <div className="actions">
          <button disabled={busy}>
            {busy ? "Reading…" : usesAI ? "Ask Claude" : "Summarize what needs attention"}
          </button>
        </div>
      </form>
      {result && (
        <div className="stack" role="status">
          <p className="answer">{result.answer}</p>
          <p className="muted small">
            {result.from_ai
              ? "Written by Claude. Check it against your tasks."
              : "Put together by fixed code, not AI."}
            {result.tool_calls.length > 0 && ` Tools used: ${result.tool_calls.join(", ")}.`}
          </p>
        </div>
      )}
    </section>
  );
}
