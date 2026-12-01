import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api, can, FORMAT_LABELS, type QuotationRow } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, formatDate, Loading, StatusBadge } from "../components/ui";

const STATUSES = ["Draft", "Under Review", "Approved", "Generated", "Sent", "Revised", "Cancelled"];

export default function Quotations() {
  const { user, meta } = useAuth();
  const navigate = useNavigate();
  const [search, setSearch] = useState("");
  const [format, setFormat] = useState("");
  const [city, setCity] = useState("");
  const [status, setStatus] = useState("");
  const params = new URLSearchParams(Object.entries({ search, quotation_format: format, city, status }).filter(([, v]) => v));
  const rows = useQuery({
    queryKey: ["quotations", params.toString()],
    queryFn: () => api.get<QuotationRow[]>(`/api/quotations?${params}`),
    placeholderData: (previous) => previous,
  });

  return (
    <>
      <div className="page-head">
        <div>
          <h1>Quotations</h1>
          <p>Search by number, subject or customer.</p>
        </div>
        {can(user, "quotation.create") && (
          <Link className="btn primary" to="/quotations/new">
            New quotation
          </Link>
        )}
      </div>
      <div className="card" style={{ marginBottom: 16 }}>
        <div className="grid cols-4">
          <input type="search" placeholder="Search…" aria-label="Search" value={search} onChange={(e) => setSearch(e.target.value)} />
          <select aria-label="Type" value={format} onChange={(e) => setFormat(e.target.value)}>
            <option value="">All types</option>
            {Object.entries(FORMAT_LABELS).map(([k, v]) => (
              <option key={k} value={k}>
                {v}
              </option>
            ))}
          </select>
          <select aria-label="Office" value={city} onChange={(e) => setCity(e.target.value)}>
            <option value="">All offices</option>
            {meta?.cities.map((c) => (
              <option key={c.id} value={c.id}>
                {c.label}
              </option>
            ))}
          </select>
          <select aria-label="Status" value={status} onChange={(e) => setStatus(e.target.value)}>
            <option value="">All statuses</option>
            {STATUSES.map((s) => (
              <option key={s}>{s}</option>
            ))}
          </select>
        </div>
      </div>
      <ErrorNote error={rows.error} />
      {rows.isLoading && <Loading />}
      {rows.data && (
        <div className="table-wrap">
          <table>
            <thead>
              <tr>
                <th>Number</th>
                <th>Customer</th>
                <th>Subject</th>
                <th>Type</th>
                <th>Office</th>
                <th>Rev</th>
                <th>Status</th>
                <th>Created by</th>
                <th>Updated</th>
              </tr>
            </thead>
            <tbody>
              {rows.data.length === 0 && (
                <tr>
                  <td colSpan={9} className="empty">
                    No quotations match these filters.
                  </td>
                </tr>
              )}
              {rows.data.map((q) => (
                <tr key={q.id} className="link" onClick={() => navigate(`/quotations/${q.id}`)}>
                  <td>
                    <Link to={`/quotations/${q.id}`} onClick={(e) => e.stopPropagation()}>
                      {q.quotation_number}
                    </Link>
                  </td>
                  <td>{q.customer_name ?? <span className="muted">—</span>}</td>
                  <td>{q.subject || <span className="muted">—</span>}</td>
                  <td>{FORMAT_LABELS[q.quotation_format] ?? q.quotation_format}</td>
                  <td style={{ textTransform: "capitalize" }}>{q.city}</td>
                  <td className="num">R{q.current_revision_number}</td>
                  <td>
                    <StatusBadge status={q.status} />
                  </td>
                  <td>{q.created_by_name ?? "—"}</td>
                  <td className="muted">{formatDate(q.updated_at)}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </>
  );
}
