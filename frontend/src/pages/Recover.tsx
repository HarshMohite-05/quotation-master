import { useState, type FormEvent } from "react";
import { Link } from "react-router-dom";
import { api } from "../api";
import { ErrorNote, Field } from "../components/ui";

export default function Recover() {
  const [identifier, setIdentifier] = useState("");
  const [token, setToken] = useState("");
  const [password, setPassword] = useState("");
  const [message, setMessage] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [done, setDone] = useState(false);

  async function send(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      const res = await api.post<{ message: string }>("/api/auth/recover", { identifier });
      setMessage(res.message);
    } catch (err) {
      setError(err);
    }
  }

  async function reset(e: FormEvent) {
    e.preventDefault();
    setError(null);
    try {
      await api.post("/api/auth/reset", { token, new_password: password });
      setDone(true);
    } catch (err) {
      setError(err);
    }
  }

  return (
    <div className="auth-page">
      <div className="card auth-card stack">
        <h1>Password recovery</h1>
        <ErrorNote error={error} />
        {done ? (
          <div className="alert ok">Password updated. You can now sign in.</div>
        ) : (
          <>
            <form className="stack" onSubmit={send}>
              <Field label="Email or employee ID" hint="A single-use token is emailed to the account's registered address.">
                <input value={identifier} onChange={(e) => setIdentifier(e.target.value)} required />
              </Field>
              <button type="submit">Email me a token</button>
              {message && <div className="alert info">{message}</div>}
            </form>
            <form className="stack" onSubmit={reset}>
              <Field label="Token">
                <input value={token} onChange={(e) => setToken(e.target.value)} required />
              </Field>
              <Field label="New password" hint="At least 8 characters, mixing letters and numbers.">
                <input type="password" autoComplete="new-password" value={password} onChange={(e) => setPassword(e.target.value)} required />
              </Field>
              <button className="primary" type="submit">
                Set password
              </button>
            </form>
          </>
        )}
        <Link to="/" className="small">
          Back to sign in
        </Link>
      </div>
    </div>
  );
}
