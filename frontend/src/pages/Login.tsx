import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { useAuth } from "../auth";
import { ErrorNote, Field } from "../components/ui";

export default function Login() {
  const { signIn } = useAuth();
  const [identifier, setIdentifier] = useState("");
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [busy, setBusy] = useState(false);

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    setError(null);
    try {
      await signIn(identifier.trim(), password);
    } catch (err) {
      setError(err);
    } finally {
      setBusy(false);
    }
  }

  return (
    <div className="auth-page">
      <form className="card auth-card stack" onSubmit={submit}>
        <div className="logo" aria-hidden>
          <svg width="22" height="22" viewBox="0 0 32 32">
            <path d="M16 3C11 10 7 15 7 20a9 9 0 0 0 18 0c0-5-4-10-9-17z" fill="#fff" />
          </svg>
        </div>
        <div>
          <h1>Nirmaan Quotation Master</h1>
          <p className="muted" style={{ margin: "4px 0 0" }}>Sign in with your employee ID or email.</p>
        </div>
        <ErrorNote error={error} />
        <Field label="Email or employee ID">
          <input autoFocus autoComplete="username" value={identifier} onChange={(e) => setIdentifier(e.target.value)} required />
        </Field>
        <Field label="Password">
          <input type="password" autoComplete="current-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
        </Field>
        <button className="primary" type="submit" disabled={busy} style={{ justifyContent: "center" }}>
          {busy ? "Signing in…" : "Sign in"}
        </button>
        <Link to="/recover" className="small">
          Forgot password?
        </Link>
      </form>
    </div>
  );
}
