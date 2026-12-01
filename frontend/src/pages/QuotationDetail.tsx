import { useEffect, useMemo, useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { useNavigate, useParams, useSearchParams } from "react-router-dom";
import { api, can, download, FORMAT_LABELS, type Customer, type PricingItem, type QuotationView, type Snapshot, type Term } from "../api";
import { useAuth } from "../auth";
import VendorPicker from "../components/VendorPicker";
import { Dialog, ErrorNote, Field, formatDate, Loading, StatusBadge } from "../components/ui";

type Tab = "details" | "pricing" | "terms" | "vendor" | "preview" | "history";

const blankItem = (n: number): PricingItem => ({ item_type: "pricing", sr_no: n, item_name: "", description: "", quantity: "1", unit: "Lot", rate: "0", tax_percent: "0", discount_percent: "0" });

const inr = (n: number) => n.toLocaleString("en-IN", { style: "currency", currency: "INR", maximumFractionDigits: 2 });

export default function QuotationDetail() {
  const { id } = useParams();
  const [params, setParams] = useSearchParams();
  const navigate = useNavigate();
  const client = useQueryClient();
  const { user } = useAuth();
  const [revision, setRevision] = useState<number | null>(null);
  const key = ["quotation", id, revision];
  const query = useQuery({
    queryKey: key,
    queryFn: () => api.get<QuotationView>(`/api/quotations/${id}${revision !== null ? `?revision=${revision}` : ""}`),
  });
  const view = query.data;
  const [draft, setDraft] = useState<Snapshot | null>(null);
  const [customerId, setCustomerId] = useState<number | null>(null);
  const [dirty, setDirty] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<unknown>(null);
  const [notice, setNotice] = useState("");
  const [confirmDelete, setConfirmDelete] = useState(false);
  const [previewUrl, setPreviewUrl] = useState<string | null>(null);

  useEffect(() => {
    if (view) {
      setDraft(structuredClone(view.snapshot));
      setCustomerId(view.quotation.customer_id);
      setDirty(false);
    }
  }, [view]);

  useEffect(() => {
    // Warn before leaving with unsaved edits.
    const handler = (e: BeforeUnloadEvent) => {
      if (dirty) e.preventDefault();
    };
    window.addEventListener("beforeunload", handler);
    return () => window.removeEventListener("beforeunload", handler);
  }, [dirty]);

  const tabs = useMemo(() => {
    const list: [Tab, string][] = [["details", "Details"], ["pricing", "Pricing"]];
    if (view?.quotation.quotation_format === "plant_equipment") list.push(["terms", "Terms"]);
    if (view?.vendor) list.push(["vendor", "Vendor content"]);
    list.push(["preview", "Preview & download"], ["history", "Revisions"]);
    return list;
  }, [view]);
  const tab = (tabs.find(([t]) => t === params.get("tab"))?.[0] ?? "details") as Tab;

  if (query.isLoading || (view && !draft)) return <Loading />;
  if (query.error || !view || !draft) return <ErrorNote error={query.error ?? "Quotation not found."} />;

  const q = view.quotation;
  const editable = view.can_edit && view.is_latest;
  const isCommercial = q.quotation_format === "commercial";

  const update = (patch: Partial<Snapshot>) => {
    setDraft((d) => ({ ...(d as Snapshot), ...patch }));
    setDirty(true);
  };
  const updateCustomer = (patch: Record<string, string>) => update({ customer: { ...(draft.customer ?? {}), ...patch } });

  async function run<T>(fn: () => Promise<T>, done?: string) {
    setBusy(true);
    setError(null);
    setNotice("");
    try {
      const result = await fn();
      if (done) setNotice(done);
      return result;
    } catch (err) {
      setError(err);
      return undefined;
    } finally {
      setBusy(false);
    }
  }

  async function save() {
    const fresh = await run(
      () =>
        api.put<QuotationView>(`/api/quotations/${q.id}/draft`, {
          revision_id: view!.revision.id,
          expected_version: q.version,
          snapshot: draft,
          customer_id: customerId !== q.customer_id ? customerId : null,
        }),
      "Saved.",
    );
    if (fresh) {
      client.setQueryData(key, fresh);
      void client.invalidateQueries({ queryKey: ["quotations"] });
      setPreviewUrl(null);
    }
  }

  async function vendorOp(op: object) {
    if (dirty) {
      setError(new Error("Save or discard your other edits before changing vendor content."));
      return;
    }
    const fresh = await run(() => api.post<QuotationView>(`/api/quotations/${q.id}/vendor/blocks`, op));
    if (fresh) {
      client.setQueryData(key, fresh);
      setPreviewUrl(null);
    }
  }

  async function newRevision() {
    const res = await run(() => api.post<{ revision_number: number }>(`/api/quotations/${q.id}/revisions`), "New revision created.");
    if (res) {
      setRevision(null);
      await client.invalidateQueries({ queryKey: ["quotation", id] });
    }
  }

  async function duplicate() {
    const res = await run(() => api.post<{ id: number }>(`/api/quotations/${q.id}/duplicate`, {}));
    if (res) navigate(`/quotations/${res.id}`);
  }

  async function remove() {
    const res = await run(() => api.del(`/api/quotations/${q.id}?expected_version=${q.version}`));
    if (res !== undefined) {
      await client.invalidateQueries({ queryKey: ["quotations"] });
      navigate("/quotations");
    }
  }

  async function loadPreview() {
    await run(async () => {
      const res = await fetch(`/api/quotations/${q.id}/preview.pdf${revision !== null ? `?revision=${revision}` : ""}`, { credentials: "same-origin" });
      if (!res.ok) throw new Error((await res.json().catch(() => ({}))).detail ?? "Preview failed.");
      if (previewUrl) URL.revokeObjectURL(previewUrl);
      setPreviewUrl(URL.createObjectURL(await res.blob()));
    });
  }

  const items = draft.pricing_items ?? [];
  const setItems = (next: PricingItem[]) => update({ pricing_items: next.map((it, i) => ({ ...it, sr_no: i + 1 })) });
  const total = items.reduce((sum, it) => sum + (Number(it.quantity) || 0) * (Number(it.rate) || 0) * (1 - (Number(it.discount_percent) || 0) / 100), 0);

  return (
    <>
      <div className="page-head">
        <div>
          <div className="row">
            <h1>{q.quotation_number}</h1>
            <StatusBadge status={q.status} />
            <span className="badge">R{view.revision.revision_number}</span>
          </div>
          <p>
            {FORMAT_LABELS[q.quotation_format]} · <span style={{ textTransform: "capitalize" }}>{q.city}</span> office
            {view.customer && ` · ${view.customer.company_name}`}
          </p>
        </div>
        <div className="row">
          {editable && (
            <>
              <button type="button" disabled={!dirty || busy} onClick={() => {
                  setDraft(structuredClone(view.snapshot));
                  setCustomerId(view.quotation.customer_id);
                  setDirty(false);
                }}>
                Discard
              </button>
              <button type="button" className="primary" disabled={!dirty || busy} onClick={() => void save()}>
                {busy && dirty ? "Saving…" : "Save draft"}
              </button>
            </>
          )}
        </div>
      </div>

      {!view.is_latest && (
        <div className="alert info" style={{ marginBottom: 12 }}>
          You are viewing revision R{view.revision.revision_number} (read-only).{" "}
          <button type="button" className="small" onClick={() => setRevision(null)}>
            Open latest
          </button>
        </div>
      )}
      {!view.can_edit && view.is_latest && <div className="alert info" style={{ marginBottom: 12 }}>You can view this quotation but not edit it.</div>}
      <ErrorNote error={error} />
      {notice && <div className="alert ok" style={{ marginBottom: 12 }}>{notice}</div>}

      <div className="tabs" role="tablist">
        {tabs.map(([t, label]) => (
          <button key={t} type="button" role="tab" aria-selected={tab === t} className={tab === t ? "on" : ""} onClick={() => setParams({ tab: t }, { replace: true })}>
            {label}
          </button>
        ))}
      </div>

      <fieldset disabled={!editable} style={{ border: 0, padding: 0, margin: 0 }}>
        {tab === "details" && (
          <div className="stack">
            <CustomerCard customerId={customerId} onPick={(c) => { setCustomerId(c?.id ?? null); setDirty(true); }} />
            <div className="card stack">
              <h2>Quotation</h2>
              <div className="grid cols-2">
                {isCommercial ? (
                  <>
                    <Field label="Plant / system name">
                      <input value={String(draft.plant_system_name ?? "")} onChange={(e) => update({ plant_system_name: e.target.value })} />
                    </Field>
                    <Field label="Quoted amount (₹)">
                      <input inputMode="decimal" value={String(draft.quoted_amount ?? "")} onChange={(e) => update({ quoted_amount: e.target.value })} />
                    </Field>
                  </>
                ) : (
                  <Field
                    label={q.quotation_format === "plant_equipment" ? "Plant / system" : "Subject"}
                    hint={q.quotation_format === "plant_equipment" ? `Printed as “Quotation for ${draft.subject || "…"}”` : undefined}
                  >
                    <input
                      placeholder={q.quotation_format === "plant_equipment" ? "e.g. MBBR STP (50 m³/day)" : undefined}
                      value={draft.subject ?? ""}
                      onChange={(e) => update({ subject: e.target.value })}
                    />
                  </Field>
                )}
                <Field label="Quotation date">
                  <input type="date" value={draft.date ?? ""} onChange={(e) => update({ date: e.target.value })} />
                </Field>
              </div>
              <div className="grid cols-3">
                <Field label="Kind attention" hint="Name printed on the letter">
                  <input value={draft.customer?.contact_person ?? ""} onChange={(e) => updateCustomer({ contact_person: e.target.value })} />
                </Field>
                <Field label="Site / project">
                  <input value={draft.customer?.site_location ?? ""} onChange={(e) => updateCustomer({ site_location: e.target.value })} />
                </Field>
                <Field label="Client address">
                  <input value={draft.customer?.address ?? ""} onChange={(e) => updateCustomer({ address: e.target.value })} />
                </Field>
              </div>
            </div>
            {q.quotation_format === "plant_equipment" && (
              <div className="card stack">
                <h2>Cover letter</h2>
                <div className="grid cols-3">
                  <Field label="Quotation no." hint={`Printed as NWTS/<financial year>/${String(draft.pe_quote_no ?? "") || "…"}`}>
                    <input value={String(draft.pe_quote_no ?? "")} onChange={(e) => update({ pe_quote_no: e.target.value })} />
                  </Field>
                  <Field label="Greeting">
                    <input value={String(draft.pe_greeting ?? "")} onChange={(e) => update({ pe_greeting: e.target.value })} />
                  </Field>
                </div>
                <Field label="Opening passage" hint={draft.pe_passage_edited ? "Custom passage." : "Standard passage; it follows the subject when you save."}>
                  <textarea rows={6} value={String(draft.introduction ?? "")} onChange={(e) => update({ introduction: e.target.value, pe_passage_edited: true })} />
                </Field>
                {Boolean(draft.pe_passage_edited) && (
                  <div>
                    <button type="button" className="small" onClick={() => update({ pe_passage_edited: false, pe_passage_mode: "Standard passage" })}>
                      Use the standard passage
                    </button>
                  </div>
                )}
              </div>
            )}
            <div className="card stack">
              <h2>Signatory</h2>
              <div className="grid cols-3">
                <Field label="Name">
                  <input value={draft.signatory?.name ?? ""} onChange={(e) => update({ signatory: { ...draft.signatory, name: e.target.value } })} />
                </Field>
                <Field label="Designation">
                  <input value={draft.signatory?.designation ?? ""} onChange={(e) => update({ signatory: { ...draft.signatory, designation: e.target.value } })} />
                </Field>
                <Field label="Email">
                  <input type="email" value={draft.signatory?.email ?? ""} onChange={(e) => update({ signatory: { ...draft.signatory, email: e.target.value } })} />
                </Field>
              </div>
            </div>
          </div>
        )}

        {tab === "pricing" && (
          <div className="card stack">
            <div className="card-head">
              <h2>Price schedule</h2>
              {!isCommercial && (
                <button type="button" onClick={() => setItems([...items, blankItem(items.length + 1)])}>
                  Add line
                </button>
              )}
            </div>
            {isCommercial ? (
              <p className="muted">Commercial quotations have one line: the plant name and quoted amount from Details.</p>
            ) : items.length === 0 ? (
              <div className="empty">No price lines yet.</div>
            ) : (
              <div className="table-wrap">
                <table className="edit-table">
                  <thead>
                    <tr>
                      <th>#</th>
                      <th style={{ minWidth: 220 }}>Item</th>
                      <th style={{ minWidth: 200 }}>Description</th>
                      <th>Qty</th>
                      <th>Unit</th>
                      <th>Rate (₹)</th>
                      <th>Disc %</th>
                      <th className="num">Amount</th>
                      <th />
                    </tr>
                  </thead>
                  <tbody>
                    {items.map((it, i) => {
                      const set = (patch: Partial<PricingItem>) => setItems(items.map((x, j) => (j === i ? { ...x, ...patch } : x)));
                      const amount = (Number(it.quantity) || 0) * (Number(it.rate) || 0) * (1 - (Number(it.discount_percent) || 0) / 100);
                      return (
                        <tr key={i}>
                          <td className="num">{i + 1}</td>
                          <td><input aria-label="Item" value={it.item_name} onChange={(e) => set({ item_name: e.target.value })} /></td>
                          <td><input aria-label="Description" value={it.description ?? ""} onChange={(e) => set({ description: e.target.value })} /></td>
                          <td><input aria-label="Quantity" inputMode="decimal" style={{ width: 70 }} value={it.quantity} onChange={(e) => set({ quantity: e.target.value })} /></td>
                          <td><input aria-label="Unit" style={{ width: 70 }} value={it.unit ?? ""} onChange={(e) => set({ unit: e.target.value })} /></td>
                          <td><input aria-label="Rate" inputMode="decimal" style={{ width: 120 }} value={it.rate} onChange={(e) => set({ rate: e.target.value })} /></td>
                          <td><input aria-label="Discount percent" inputMode="decimal" style={{ width: 70 }} value={it.discount_percent ?? "0"} onChange={(e) => set({ discount_percent: e.target.value })} /></td>
                          <td className="num">{inr(amount)}</td>
                          <td>
                            <button type="button" className="small danger" aria-label="Remove line" onClick={() => setItems(items.filter((_, j) => j !== i))}>
                              ✕
                            </button>
                          </td>
                        </tr>
                      );
                    })}
                  </tbody>
                </table>
              </div>
            )}
            {!isCommercial && items.length > 0 && (
              <div className="row">
                <span className="spacer" />
                <strong>Total before tax: {inr(total)}</strong>
              </div>
            )}
            <p className="muted small" style={{ margin: 0 }}>Final totals, GST and amount-in-words are calculated on save, exactly as in the printed quotation.</p>
          </div>
        )}

        {tab === "terms" && (
          <div className="grid cols-2">
            <TermsCard
              title="Commercial terms"
              enabled={draft.add_commercial_terms !== false}
              onEnabled={(v) => update({ add_commercial_terms: v })}
              terms={draft.commercial_terms ?? []}
              onChange={(t) => update({ commercial_terms: t, terms: t })}
            />
            <TermsCard
              title="Agreement terms"
              enabled={draft.add_agreement_terms !== false}
              onEnabled={(v) => update({ add_agreement_terms: v })}
              terms={draft.agreement_terms ?? []}
              onChange={(t) => update({ agreement_terms: t })}
            />
          </div>
        )}
      </fieldset>

      {tab === "vendor" && view.vendor && <VendorPicker view={view} busy={busy} onOp={(op) => void vendorOp(op)} />}

      {tab === "preview" && (
        <div className="card stack">
          <div className="card-head">
            <div>
              <h2>Preview & download</h2>
              <p className="muted small" style={{ margin: "4px 0 0" }}>
                {dirty ? "You have unsaved edits. Save first; the preview shows the saved draft." : "Rendered from the saved draft with the office letterhead."}
              </p>
            </div>
            <div className="row">
              <button type="button" disabled={busy} onClick={() => void loadPreview()}>
                {previewUrl ? "Refresh preview" : "Show preview"}
              </button>
              {can(user, "quotation.download") && (
                <>
                  <button type="button" className="primary" disabled={busy || dirty} onClick={() => void run(() => download(`/api/quotations/${q.id}/download?kind=docx${revision !== null ? `&revision=${revision}` : ""}`, `${q.quotation_number.replace(/\//g, "_")}.docx`), "Word file downloaded.")}>
                    Download Word
                  </button>
                  <button type="button" disabled={busy || dirty} onClick={() => void run(() => download(`/api/quotations/${q.id}/download?kind=pdf${revision !== null ? `&revision=${revision}` : ""}`, `${q.quotation_number.replace(/\//g, "_")}.pdf`), "PDF downloaded.")}>
                    Download PDF
                  </button>
                </>
              )}
            </div>
          </div>
          <ReadyChecklist quotationId={q.id} revision={revision} stamp={`${q.version}-${view.revision.id}`} />
          {busy && !previewUrl && <Loading label="Rendering the quotation…" />}
          {previewUrl ? <iframe className="preview-frame" title="Quotation preview" src={previewUrl} /> : !busy && <div className="empty">Show the preview to see every page as it will print.</div>}
        </div>
      )}

      {tab === "history" && (
        <div className="card stack">
          <div className="card-head">
            <h2>Revisions</h2>
            <div className="row">
              {can(user, "quotation.create") && (
                <button type="button" disabled={busy} onClick={() => void duplicate()}>
                  Duplicate as new quotation
                </button>
              )}
              {view.can_edit && can(user, "quotation.revision") && (
                <button type="button" disabled={busy || dirty} onClick={() => void newRevision()}>
                  Create new revision
                </button>
              )}
              {view.can_edit && (
                <button type="button" className="danger" disabled={busy} onClick={() => setConfirmDelete(true)}>
                  Delete quotation
                </button>
              )}
            </div>
          </div>
          <div className="table-wrap">
            <table>
              <thead>
                <tr>
                  <th>Revision</th>
                  <th>Saved</th>
                  <th />
                </tr>
              </thead>
              <tbody>
                {[...view.revisions].reverse().map((r) => (
                  <tr key={r.revision_number}>
                    <td>R{r.revision_number}{r.revision_number === q.current_revision_number && " (latest)"}</td>
                    <td className="muted">{formatDate(r.created_at)}</td>
                    <td>
                      {r.revision_number !== view.revision.revision_number && (
                        <button type="button" className="small" onClick={() => setRevision(r.revision_number === q.current_revision_number ? null : r.revision_number)}>
                          Open
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {confirmDelete && (
        <Dialog title="Delete quotation?" onClose={() => setConfirmDelete(false)}>
          <div className="stack">
            <p style={{ margin: 0 }}>
              {q.quotation_number} and all of its revisions and generated files will be deleted. The quotation number stays reserved and will not be reused.
            </p>
            <div className="row">
              <span className="spacer" />
              <button type="button" onClick={() => setConfirmDelete(false)}>
                Cancel
              </button>
              <button type="button" className="danger" disabled={busy} onClick={() => void remove()}>
                Delete permanently
              </button>
            </div>
          </div>
        </Dialog>
      )}
    </>
  );
}

function ReadyChecklist({ quotationId, revision, stamp }: { quotationId: number; revision: number | null; stamp: string }) {
  const checks = useQuery({
    queryKey: ["checks", quotationId, revision, stamp],
    queryFn: () => api.get<{ ready: boolean; problems: string[] }>(`/api/quotations/${quotationId}/checks${revision !== null ? `?revision=${revision}` : ""}`),
  });
  if (!checks.data) return null;
  if (checks.data.ready) return <div className="alert ok">Ready for final download.</div>;
  return (
    <div className="alert warn">
      <strong>Fix these before the final download:</strong>
      <ul style={{ margin: "6px 0 0", paddingLeft: 20 }}>
        {checks.data.problems.map((p) => (
          <li key={p}>{p}</li>
        ))}
      </ul>
    </div>
  );
}

function CustomerCard({ customerId, onPick }: { customerId: number | null; onPick: (c: Customer | null) => void }) {
  const customers = useQuery({ queryKey: ["customers"], queryFn: () => api.get<Customer[]>("/api/customers") });
  const current = customers.data?.find((c) => c.id === customerId);
  return (
    <div className="card stack">
      <h2>Customer</h2>
      <Field label="Customer" hint="Add new customers on the Customers page.">
        <select value={customerId ?? ""} onChange={(e) => onPick(customers.data?.find((c) => c.id === Number(e.target.value)) ?? null)}>
          <option value="">Select a customer…</option>
          {customers.data?.map((c) => (
            <option key={c.id} value={c.id}>
              {c.company_name}
              {c.city ? ` — ${c.city}` : ""}
            </option>
          ))}
        </select>
      </Field>
      {current && (
        <p className="muted small" style={{ margin: 0 }}>
          {[current.contact_person, current.address, current.city, current.gstin && `GSTIN ${current.gstin}`].filter(Boolean).join(" · ")}
        </p>
      )}
    </div>
  );
}

function TermsCard({ title, enabled, onEnabled, terms, onChange }: { title: string; enabled: boolean; onEnabled: (v: boolean) => void; terms: Term[]; onChange: (t: Term[]) => void }) {
  const set = (i: number, patch: Partial<Term>) => onChange(terms.map((t, j) => (j === i ? { ...t, ...patch } : t)));
  return (
    <div className="card">
      <div className="card-head">
        <h2>{title}</h2>
        <label className="choice">
          <input type="checkbox" checked={enabled} onChange={(e) => onEnabled(e.target.checked)} />
          Include
        </label>
      </div>
      {enabled &&
        terms.map((t, i) => (
          <div className="term stack" key={t.id ?? i}>
            <label className="choice">
              <input type="checkbox" checked={t.selected !== false} onChange={(e) => set(i, { selected: e.target.checked })} />
              {t.title}
            </label>
            {t.selected !== false &&
              (t.options && t.options.length > 1 ? (
                <select value={t.text} onChange={(e) => set(i, { text: e.target.value })}>
                  {!t.text && <option value="">Choose an option…</option>}
                  {t.text && !t.options.includes(t.text) && <option>{t.text}</option>}
                  {t.options.map((o) => (
                    <option key={o}>{o}</option>
                  ))}
                </select>
              ) : (
                <textarea value={t.text} onChange={(e) => set(i, { text: e.target.value })} />
              ))}
          </div>
        ))}
    </div>
  );
}
