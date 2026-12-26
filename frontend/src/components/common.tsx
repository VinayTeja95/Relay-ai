import type { ReactNode } from "react";

import { useApp } from "../state";
import { Icon } from "./Icon";

export function PageHeader({
  title,
  intro,
  children,
}: {
  title: string;
  intro?: string;
  children?: ReactNode;
}) {
  return (
    <header className="page-header">
      <div>
        <h1>{title}</h1>
        {intro && <p className="muted">{intro}</p>}
      </div>
      {children && <div className="actions">{children}</div>}
    </header>
  );
}

export function Empty({ title, children }: { title: string; children?: ReactNode }) {
  return (
    <div className="empty">
      <span className="empty-mark">
        <Icon name="inbox" />
      </span>
      <h2>{title}</h2>
      {children}
    </div>
  );
}

export function Loading({ error }: { error?: string }) {
  const { refresh } = useApp();
  return error ? (
    <div className="notice error" role="alert">
      <p>{error}</p>
      <button onClick={refresh}>Try again</button>
    </div>
  ) : (
    <p className="loading" role="status">
      Loading…
    </p>
  );
}

export function Field({ label, children }: { label: string; children: ReactNode }) {
  return (
    <label className="field">
      <span>{label}</span>
      {children}
    </label>
  );
}
