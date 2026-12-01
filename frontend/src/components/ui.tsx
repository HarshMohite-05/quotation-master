import { cloneElement, useId, type ReactElement, type ReactNode } from "react";

export function ErrorNote({ error }: { error: unknown }) {
  if (!error) return null;
  const message = error instanceof Error ? error.message : String(error);
  return (
    <div className="alert error" role="alert">
      {message}
    </div>
  );
}

export function Loading({ label = "Loading…" }: { label?: string }) {
  return (
    <div className="row muted" role="status">
      <span className="spinner" /> {label}
    </div>
  );
}

export function StatusBadge({ status }: { status: string }) {
  return <span className={`badge ${status.replace(/\s+/g, "")}`}>{status}</span>;
}

export function Field({ label, hint, children }: { label: string; hint?: string; children: ReactElement }) {
  const id = useId();
  // Explicit for/id (not a wrapping label, which would fold a select's option text into
  // the name) and a described-by hint keep each field's accessible name exactly its label.
  const control = cloneElement(children, { id, ...(hint ? { "aria-describedby": `${id}-hint` } : {}) });
  return (
    <div className="field">
      <label htmlFor={id} style={{ fontSize: "0.88rem", fontWeight: 550 }}>
        {label}
      </label>
      {control}
      {hint && (
        <span className="hint" id={`${id}-hint`}>
          {hint}
        </span>
      )}
    </div>
  );
}

export function Dialog({ title, children, onClose }: { title: string; children: ReactNode; onClose: () => void }) {
  return (
    <div className="dialog-backdrop" onMouseDown={(e) => e.target === e.currentTarget && onClose()}>
      <div className="card dialog" role="dialog" aria-modal="true" aria-label={title}>
        <div className="card-head">
          <h2>{title}</h2>
          <button type="button" className="ghost" onClick={onClose} aria-label="Close">
            ✕
          </button>
        </div>
        {children}
      </div>
    </div>
  );
}

export const formatDate = (value?: string | null) =>
  value ? new Date(value.endsWith("Z") || value.includes("+") ? value : value + "Z").toLocaleString("en-IN", { dateStyle: "medium", timeStyle: "short" }) : "—";
