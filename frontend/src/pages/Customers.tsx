import { useState, type FormEvent } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { api, can, type Customer } from "../api";
import { useAuth } from "../auth";
import { Dialog, ErrorNote, Field, Loading } from "../components/ui";

const FIELDS: [keyof Customer, string, string?][] = [
  ["company_name", "Company name"],
  ["contact_person", "Contact person"],
  ["email", "Email", "email"],
  ["phone", "Phone", "tel"],
  ["address", "Address"],
  ["city", "City"],
  ["state", "State"],
  ["pincode", "PIN code"],
  ["gstin", "GSTIN"],
];

export default function Customers() {
  const { user } = useAuth();
  const client = useQueryClient();
  const [search, setSearch] = useState("");
  const [editing, setEditing] = useState<Partial<Customer> | null>(null);
  const [error, setError] = useState<unknown>(null);
  const list = useQuery({
    queryKey: ["customers", search],
    queryFn: () => api.get<Customer[]>(`/api/customers${search ? `?search=${encodeURIComponent(search)}` : ""}`),
    placeholderData: (p) => p,
  });
  const canEdit = can(user, "quotation.create");

  async function save(e: FormEvent) {
    e.preventDefault();
    if (!editing) return;
    setError(null);
    const body = Object.fromEntries(FIELDS.map(([k]) => [k, (editing[k] as string | undefined)?.trim() || null]));
    try {
      if (editing.id) await api.put(`/api/customers/${editing.id}`, body);
      else await api.post("/api/customers", body);
      await client.invalidateQueries({ queryKey: ["customers"] });
      setEditing(null);
    } catch (err) {
      setError(err);
    }
  }

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Customers</h1>
          <p>Customer details are copied into each quotation when it is saved.</p>
        </div>
        {canEdit && (
          <button type="button" className="primary" onClick={() => setEditing({})}>
            Add customer
          </button>
        )}
      </div>
      <input type="search" placeholder="Search customers…" aria-label="Search customers" value={search} onChange={(e) => setSearch(e.target.value)} style={{ maxWidth: 360, marginBottom: 14 }} />
      <ErrorNote error={list.error} />
      {list.isLoading && <Loading />}
      {list.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Company</th>
                <th>Contact</th>
                <th>Email</th>
                <th>Phone</th>
                <th>City</th>
                <th>GSTIN</th>
                {canEdit && <th />}
              </tr>
            </thead>
            <tbody>
              {list.data.length === 0 && (
                <tr>
                  <td colSpan={7} className="empty">
                    No customers yet.
                  </td>
                </tr>
              )}
              {list.data.map((c) => (
                <tr key={c.id}>
                  <td>{c.company_name}</td>
                  <td>{c.contact_person ?? "—"}</td>
                  <td>{c.email ?? "—"}</td>
                  <td>{c.phone ?? "—"}</td>
                  <td>{c.city ?? "—"}</td>
                  <td>{c.gstin ?? "—"}</td>
                  {canEdit && (
                    <td>
                      <button type="button" className="small" onClick={() => setEditing(c)}>
                        Edit
                      </button>
                    </td>
                  )}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      {editing && (
        <Dialog title={editing.id ? "Edit customer" : "Add customer"} onClose={() => setEditing(null)}>
          <form className="stack" onSubmit={save}>
            <ErrorNote error={error} />
            <div className="grid cols-2">
              {FIELDS.map(([k, label, type]) => (
                <Field key={k} label={label}>
                  <input
                    type={type ?? "text"}
                    required={k === "company_name"}
                    value={(editing[k] as string | null | undefined) ?? ""}
                    onChange={(e) => setEditing({ ...editing, [k]: e.target.value })}
                  />
                </Field>
              ))}
            </div>
            <div className="row">
              <span className="spacer" />
              <button type="button" onClick={() => setEditing(null)}>
                Cancel
              </button>
              <button type="submit" className="primary">
                Save customer
              </button>
            </div>
          </form>
        </Dialog>
      )}
    </>
  );
}
