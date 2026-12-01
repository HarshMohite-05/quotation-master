import { useQuery } from "@tanstack/react-query";
import { Link, useNavigate } from "react-router-dom";
import { api, can, FORMAT_LABELS, type QuotationRow } from "../api";
import { useAuth } from "../auth";
import { ErrorNote, formatDate, Loading, StatusBadge } from "../components/ui";

interface Summary {
  total: number;
  by_status: Record<string, number>;
  by_format: Record<string, number>;
  recent: QuotationRow[];
}

export default function Dashboard() {
  const { user } = useAuth();
  const navigate = useNavigate();
  const summary = useQuery({ queryKey: ["summary"], queryFn: () => api.get<Summary>("/api/quotations/summary") });
  const data = summary.data;
  return (
    <>
      <div className="page-head">
        <div>
          <h1>Good to see you, {user?.full_name.split(" ")[0]}</h1>
          <p>{can(user, "quotation.view_all") ? "All quotations across offices." : "Your quotations."}</p>
        </div>
        {can(user, "quotation.create") && (
          <Link className="btn primary" to="/quotations/new">
            New quotation
          </Link>
        )}
      </div>
      <ErrorNote error={summary.error} />
      {summary.isLoading && <Loading />}
      {data && (
        <>
          <div className="grid cols-4">
            {[
              ["Total", data.total],
              ["Drafts", data.by_status["Draft"] ?? 0],
              ["Generated", data.by_status["Generated"] ?? 0],
              ["Sent", data.by_status["Sent"] ?? 0],
            ].map(([label, value]) => (
              <div className="card stat" key={label}>
                <div className="label">{label}</div>
                <div className="value">{value}</div>
              </div>
            ))}
          </div>
          <div className="card" style={{ marginTop: 16 }}>
            <div className="card-head">
              <h2>Recent quotations</h2>
              <Link to="/quotations">View all</Link>
            </div>
            {data.recent.length === 0 ? (
              <div className="empty">No quotations yet. Start one with “New quotation”.</div>
            ) : (
              <div className="table-wrap">
                <table>
                  <thead>
                    <tr>
                      <th>Number</th>
                      <th>Customer</th>
                      <th>Type</th>
                      <th>Status</th>
                      <th>Updated</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.recent.map((q) => (
                      <tr key={q.id} className="link" onClick={() => navigate(`/quotations/${q.id}`)}>
                        <td>
                          <Link to={`/quotations/${q.id}`} onClick={(e) => e.stopPropagation()}>
                            {q.quotation_number}
                          </Link>
                        </td>
                        <td>{q.customer_name ?? <span className="muted">—</span>}</td>
                        <td>{FORMAT_LABELS[q.quotation_format] ?? q.quotation_format}</td>
                        <td>
                          <StatusBadge status={q.status} />
                        </td>
                        <td className="muted">{formatDate(q.updated_at)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            )}
          </div>
        </>
      )}
    </>
  );
}
