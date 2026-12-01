import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, type User } from "../api";
import { useAuth } from "../auth";
import { Dialog, ErrorNote, Field, Loading } from "../components/ui";

const blank = { employee_id: "", email: "", full_name: "", role: "employee", city: "mumbai", password: "" };

export default function Employees() {
  const { user: me } = useAuth();
  const client = useQueryClient();
  const list = useQuery({ queryKey: ["employees"], queryFn: () => api.get<User[]>("/api/employees") });
  const [adding, setAdding] = useState<typeof blank | null>(null);
  const [resetting, setResetting] = useState<User | null>(null);
  const [password, setPassword] = useState("");
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");

  async function act(fn: () => Promise<unknown>, done: string) {
    setError(null);
    setNotice("");
    try {
      await fn();
      await client.invalidateQueries({ queryKey: ["employees"] });
      setNotice(done);
      return true;
    } catch (err) {
      setError(err);
      return false;
    }
  }

  async function create(e: FormEvent) {
    e.preventDefault();
    if (!adding) return;
    const ok = await act(() => api.post("/api/employees", { ...adding, password: adding.password || null }), "Employee added.");
    if (ok) setAdding(null);
  }

  async function reset(e: FormEvent) {
    e.preventDefault();
    if (!resetting) return;
    const ok = await act(() => api.post(`/api/employees/${resetting.id}/password`, { new_password: password }), `Password reset for ${resetting.full_name}.`);
    if (ok) {
      setResetting(null);
      setPassword("");
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Employees</h1>
          <p>Roles decide what each person can see and do.</p>
        </div>
        <button type="button" className="primary" onClick={() => setAdding({ ...blank })}>
          Add employee
        </button>
      </div>
      {!adding && !resetting && <ErrorNote error={error} />}
      {notice && <div className="alert ok" style={{ marginBottom: 12 }}>{notice}</div>}
      {list.isLoading && <Loading />}
      <ErrorNote error={list.error} />
      {list.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Name</th>
                <th>Employee ID</th>
                <th>Email</th>
                <th>Role</th>
                <th>Office</th>
                <th>Status</th>
                <th />
              </tr>
            </thead>
            <tbody>
              {list.data.map((u) => (
                <tr key={u.id}>
                  <td>{u.full_name}</td>
                  <td>{u.employee_id}</td>
                  <td>{u.email}</td>
                  <td style={{ textTransform: "capitalize" }}>{u.role}</td>
                  <td style={{ textTransform: "capitalize" }}>{u.city ?? "—"}</td>
                  <td>
                    <span className={`badge ${u.is_active ? "Approved" : "Cancelled"}`}>{u.is_active ? "Active" : "Inactive"}</span>
                  </td>
                  <td>
                    <div className="row">
                      <button type="button" className="small" onClick={() => setResetting(u)}>
                        Reset password
                      </button>
                      {u.id !== me?.id && (
                        <button
                          type="button"
                          className={`small${u.is_active ? " danger" : ""}`}
                          onClick={() => void act(() => api.patch(`/api/employees/${u.id}`, { active: !u.is_active }), `${u.full_name} ${u.is_active ? "deactivated" : "reactivated"}.`)}
                        >
                          {u.is_active ? "Deactivate" : "Reactivate"}
                        </button>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {adding && (
        <Dialog title="Add employee" onClose={() => setAdding(null)}>
          <form className="stack" onSubmit={create}>
            <ErrorNote error={error} />
            <div className="grid cols-2">
              <Field label="Full name">
                <input required value={adding.full_name} onChange={(e) => setAdding({ ...adding, full_name: e.target.value })} />
              </Field>
              <Field label="Employee ID">
                <input required value={adding.employee_id} onChange={(e) => setAdding({ ...adding, employee_id: e.target.value })} />
              </Field>
              <Field label="Email">
                <input required type="email" value={adding.email} onChange={(e) => setAdding({ ...adding, email: e.target.value })} />
              </Field>
              <Field label="Role">
                <select value={adding.role} onChange={(e) => setAdding({ ...adding, role: e.target.value })}>
                  <option value="employee">Employee / Sales</option>
                  <option value="director">Director</option>
                  <option value="admin">Administrator</option>
                </select>
              </Field>
              <Field label="Office">
                <select value={adding.city} onChange={(e) => setAdding({ ...adding, city: e.target.value })}>
                  <option value="mumbai">Mumbai</option>
                  <option value="ahmedabad">Ahmedabad</option>
                </select>
              </Field>
              <Field label="Initial password" hint="Optional. Without one, they set it via email recovery.">
                <input type="password" autoComplete="new-password" value={adding.password} onChange={(e) => setAdding({ ...adding, password: e.target.value })} />
              </Field>
            </div>
            <div className="row">
              <span className="spacer" />
              <button type="button" onClick={() => setAdding(null)}>
                Cancel
              </button>
              <button type="submit" className="primary">
                Add employee
              </button>
            </div>
          </form>
        </Dialog>
      )}

      {resetting && (
        <Dialog title={`Reset password — ${resetting.full_name}`} onClose={() => setResetting(null)}>
          <form className="stack" onSubmit={reset}>
            <ErrorNote error={error} />
            <Field label="New password" hint="At least 8 characters, mixing letters and numbers. This signs them out everywhere.">
              <input type="password" autoComplete="new-password" required value={password} onChange={(e) => setPassword(e.target.value)} />
            </Field>
            <div className="row">
              <span className="spacer" />
              <button type="button" onClick={() => setResetting(null)}>
                Cancel
              </button>
              <button type="submit" className="primary">
                Reset password
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </>
  );
}
