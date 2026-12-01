import { useState, type FormEvent } from "react";
import { api } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, Field } from "../components/ui";

export default function Account() {
  const { user } = useAuth();
  const [current, setCurrent] = useState("");
  const [next, setNext] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [saved, setSaved] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setError(null);
    setSaved(false);
    try {
      await api.post("/api/auth/change-password", { current_password: current, new_password: next });
      setSaved(true);
      setCurrent("");
      setNext("");
    } catch (err) {
      setError(err);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>My account</h1>
          <p>
            {user?.full_name} · {user?.employee_id} · {user?.email}
          </p>
        </div>
      </div>
      <form className="card stack" style={{ maxWidth: 460 }} onSubmit={submit}>
        <h2>Change password</h2>
        <p className="muted small" style={{ margin: 0 }}>
          Changing your password signs you out everywhere else.
        </p>
        <ErrorNote error={error} />
        {saved && <div className="alert ok">Password changed.</div>}
        <Field label="Current password">
          <input type="password" autoComplete="current-password" value={current} onChange={(e) => setCurrent(e.target.value)} required />
        </Field>
        <Field label="New password" hint="At least 8 characters, mixing letters and numbers.">
          <input type="password" autoComplete="new-password" value={next} onChange={(e) => setNext(e.target.value)} required />
        </Field>
        <div>
          <button className="primary" type="submit">
            Change password
          </button>
        </div>
      </form>
    </>
  );
}
