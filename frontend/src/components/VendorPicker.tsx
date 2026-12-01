import { useMemo, useState } from "react";
import type { QuotationView, VendorBlock } from "../api";

type Op = { action: "add" | "remove" | "reorder" | "format" | "use_selected" | "confirm"; block_ids?: string[]; list_style?: string | null; enabled?: boolean };

function Preview({ block }: { block: VendorBlock }) {
  if (block.kind === "table" && Array.isArray(block.rows)) {
    const rows = block.rows.slice(0, 4);
    return (
      <table className="mini-table">
        <tbody>
          {rows.map((r, i) => (
            <tr key={i}>
              {r.map((c, j) => (
                <td key={j}>{c.length > 40 ? c.slice(0, 40) + "…" : c}</td>
              ))}
            </tr>
          ))}
        </tbody>
        {block.rows.length > 4 && <caption className="small muted" style={{ captionSide: "bottom", textAlign: "left" }}>+{block.rows.length - 4} more rows</caption>}
      </table>
    );
  }
  return <div className="text">{block.text || block.title}</div>;
}

export default function VendorPicker({
  view,
  busy,
  onOp,
}: {
  view: QuotationView;
  busy: boolean;
  onOp: (op: Op) => void;
}) {
  const vendor = view.vendor!;
  const editable = view.can_edit && view.is_latest;
  const [selected, setSelected] = useState<Set<string>>(new Set());
  const [filter, setFilter] = useState("");
  const pickedIds = useMemo(() => new Set(vendor.picked.map((b) => b.id)), [vendor.picked]);
  const search = filter.trim().toLowerCase();
  const available = vendor.blocks.filter(
    (b) => !pickedIds.has(b.id) && (!search || (b.text + " " + b.title).toLowerCase().includes(search)),
  );
  const eligible = vendor.blocks.filter((b) => !b.locked && !pickedIds.has(b.id));
  const selectedBlocks = eligible.filter((b) => selected.has(b.id));
  const matchingBlocks = available.filter((b) => !b.locked);
  const hasFilter = search.length > 0;

  const toggle = (id: string) =>
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });

  function move(index: number, delta: number) {
    const ids = vendor.picked.map((b) => b.id);
    const target = index + delta;
    if (target < 0 || target >= ids.length) return;
    [ids[index], ids[target]] = [ids[target], ids[index]];
    onOp({ action: "reorder", block_ids: ids });
  }

  return (
    <div className="stack">
      <div className="card">
        <div className="card-head">
          <div>
            <h2>Vendor document</h2>
            <p className="muted small" style={{ margin: "4px 0 0" }}>
              {vendor.source_file} · {vendor.page_count} pages · read as {vendor.method.replace(/_/g, " ")}
            </p>
          </div>
          <label className="choice">
            <input
              type="checkbox"
              checked={vendor.use_selected_blocks}
              disabled={!editable || busy}
              onChange={(e) => onOp({ action: "use_selected", enabled: e.target.checked })}
            />
            Use picked vendor content in the quotation
          </label>
        </div>
        {vendor.warnings.map((w) => (
          <div key={w} className="alert warn" style={{ marginBottom: 8 }}>
            {w}
          </div>
        ))}
        {vendor.page_count > 0 && (
          <div className="pages">
            {Array.from({ length: vendor.page_count }, (_, i) => (
              <img key={i} src={`/api/quotations/${view.quotation.id}/vendor/pages/${i + 1}`} alt={`Vendor page ${i + 1}`} loading="lazy" />
            ))}
          </div>
        )}
      </div>

      <div className="picker">
        <div className="card">
          <div className="card-head">
            <h2>Vendor content</h2>
            <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
              <button
                type="button"
                className="small"
                disabled={!editable || busy || matchingBlocks.length === 0}
                onClick={() => {
                  onOp({ action: "add", block_ids: matchingBlocks.map((b) => b.id) });
                }}
              >
                Add all {hasFilter ? "matching" : "content"} ({matchingBlocks.length})
              </button>
              <button
                type="button"
                className="primary small"
                disabled={!editable || busy || selectedBlocks.length === 0}
                onClick={() => {
                  onOp({ action: "add", block_ids: selectedBlocks.map((b) => b.id) });
                }}
              >
                Add {selectedBlocks.length || "selected"} to quotation
              </button>
            </div>
          </div>
          <input type="search" placeholder="Filter content…" aria-label="Filter vendor content" value={filter} onChange={(e) => setFilter(e.target.value)} style={{ marginBottom: 10 }} />
          <p className="small muted" style={{ margin: "0 0 10px" }}>
            Add all {hasFilter ? "matching content" : "content"} in document order, or tick individual items.
            {" "}Content replaced by your own pages and items already added are skipped.
          </p>
          <div className="block-list">
            {available.length === 0 && <div className="empty small">Everything matching is already in the quotation.</div>}
            {available.map((b) => (
              <label key={b.id} className={`block ${b.kind}${b.locked ? " locked" : ""}`}>
                <input type="checkbox" disabled={!editable || busy || b.locked} checked={selected.has(b.id)} onChange={() => toggle(b.id)} />
                <div>
                  <div className="kind">
                    {b.kind}
                    {b.locked && " · replaced by your own pages"}
                  </div>
                  <div className="text">{b.kind === "table" ? `${b.title} (${b.rows} rows)` : b.text}</div>
                </div>
                <span />
              </label>
            ))}
          </div>
        </div>

        <div className="card">
          <div className="card-head">
            <h2>In this quotation ({vendor.picked.length})</h2>
          </div>
          {vendor.picked.length > 0 && (
            <label className={`choice alert ${vendor.confirmed ? "ok" : "warn"}`} style={{ marginBottom: 10 }}>
              <input
                type="checkbox"
                checked={vendor.confirmed}
                disabled={!editable || busy}
                onChange={(e) => onOp({ action: "confirm", enabled: e.target.checked })}
              />
              I checked the selected text, tables, quantities and numeric ranges against the vendor quotation.
            </label>
          )}
          <div className="block-list">
            {vendor.picked.length === 0 && <div className="empty small">Pick vendor content on the left. It appears here in document order.</div>}
            {vendor.picked.map((b, i) => (
              <div key={b.id} className={`block ${b.kind}`}>
                <span className="small muted" style={{ fontVariantNumeric: "tabular-nums" }}>
                  {i + 1}
                </span>
                <div>
                  <div className="kind">{b.kind === "list" ? (b.editor_format?.list === "Numbered" ? "numbered list" : "bullets") : b.kind}</div>
                  <Preview block={b} />
                </div>
                {editable && (
                  <div className="actions">
                    <button type="button" className="small" aria-label="Move up" disabled={busy || i === 0} onClick={() => move(i, -1)}>
                      ↑
                    </button>
                    <button type="button" className="small" aria-label="Move down" disabled={busy || i === vendor.picked.length - 1} onClick={() => move(i, 1)}>
                      ↓
                    </button>
                    {(b.kind === "paragraph" || b.kind === "list") && (
                      <select
                        aria-label="Display as"
                        className="small"
                        value={b.kind === "list" ? b.editor_format?.list ?? "Bullets" : ""}
                        disabled={busy}
                        onChange={(e) => onOp({ action: "format", block_ids: [b.id], list_style: e.target.value || null })}
                        style={{ padding: "3px 4px", fontSize: "0.8rem" }}
                      >
                        <option value="">Paragraph</option>
                        <option value="Bullets">Bullets</option>
                        <option value="Numbered">Numbered</option>
                      </select>
                    )}
                    <button type="button" className="small danger" aria-label="Remove" disabled={busy} onClick={() => onOp({ action: "remove", block_ids: [b.id] })}>
                      ✕
                    </button>
                  </div>
                )}
              </div>
            ))}
          </div>
        </div>
      </div>
    </div>
  );
}
