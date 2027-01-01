"use client";
import React, { useCallback, useEffect, useMemo, useState } from "react";
import { ArrowRight, ExternalLink, Eye, Plus, Search, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, ProgressStepper, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface SalesDocLine {
  id: string;
  sku_snapshot: string;
  name_snapshot: string;
  hs_code_snapshot?: string;
  unit_snapshot?: string;
  quantity: string;
  unit_price: string;
  line_amount: string;
}

interface SalesDoc {
  id: string;
  number: string;
  revision: number;
  status: string;
  buyer_name_snapshot: string;
  buyer_address_snapshot?: string;
  date: string;
  currency: string;
  incoterm: string;
  subtotal: string;
  discount?: string;
  freight?: string;
  insurance?: string;
  other_charges?: string;
  grand_total: string;
  amount_in_words: string;
  notes?: string;
  version: number;
  lines: SalesDocLine[];
}

interface RefItem {
  id: string;
  name: string;
  sku?: string;
  selling_price?: string;
}

const INCOTERMS = ["EXW", "FCA", "CPT", "CIP", "DAP", "DPU", "DDP", "FAS", "FOB", "CFR", "CIF"];
const WORKFLOW_STEPS = ["draft", "submitted", "approved", "issued"];

export function SalesDocManager({
  endpoint,
  title,
  subtitle,
  convertLabel,
  canRevise = true,
}: {
  endpoint: "quotations" | "proformas" | "sales-orders";
  title: string;
  subtitle: string;
  convertLabel?: string;
  canRevise?: boolean;
}) {
  const [docs, setDocs] = useState<SalesDoc[]>([]);
  const [buyers, setBuyers] = useState<RefItem[]>([]);
  const [products, setProducts] = useState<RefItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [selected, setSelected] = useState<SalesDoc | null>(null);

  const [buyerId, setBuyerId] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [incoterm, setIncoterm] = useState("FOB");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [freight, setFreight] = useState("0");
  const [discount, setDiscount] = useState("0");
  const [notes, setNotes] = useState("");
  const [lines, setLines] = useState<{ product: string; quantity: string; unit_price: string }[]>([
    { product: "", quantity: "1", unit_price: "0" },
  ]);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (statusFilter) qs.set("status", statusFilter);
      const [d, b, p] = await Promise.all([
        api.get<PagedResponse<SalesDoc>>(`${endpoint}${qs.toString() ? "?" + qs.toString() : ""}`),
        api.get<PagedResponse<RefItem>>("partners?partner_type=buyer"),
        api.get<PagedResponse<RefItem>>("products"),
      ]);
      const list = unwrapList(d);
      setDocs(list);
      setBuyers(unwrapList(b));
      setProducts(unwrapList(p));
      setSelected((prev) => (prev ? list.find((x) => x.id === prev.id) || null : null));
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setLoading(false);
    }
  }, [endpoint, search, statusFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const previewSubtotal = useMemo(
    () => lines.reduce((sum, l) => sum + (Number(l.quantity) || 0) * (Number(l.unit_price) || 0), 0),
    [lines]
  );
  const previewTotal = previewSubtotal - (Number(discount) || 0) + (Number(freight) || 0);

  const runAction = async (id: string, action: string, body?: unknown, label?: string) => {
    setError("");
    setSuccess("");
    try {
      await api.post(`${endpoint}/${id}/${action}`, body);
      setSuccess(label || `Action '${action}' completed.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post(endpoint, {
        buyer: buyerId,
        date,
        currency,
        incoterm,
        freight,
        discount,
        notes,
        lines: lines.filter((l) => l.product),
      });
      setOpen(false);
      setLines([{ product: "", quantity: "1", unit_price: "0" }]);
      setFreight("0");
      setDiscount("0");
      setNotes("");
      setSuccess(`${title.replace(/s$/, "")} created.`);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title={title}
        subtitle={subtitle}
        badge={`${docs.length} records`}
        actions={
          <button
            className="btn-primary"
            onClick={() => {
              setOpen(true);
              if (!buyerId && buyers[0]) setBuyerId(buyers[0].id);
            }}
          >
            <Plus className="h-4 w-4" /> New {title.replace(/s$/, "")}
          </button>
        }
      />

      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {/* Search & Filter Toolbar */}
      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input
            className="input pl-10"
            placeholder={`Search ${title.toLowerCase()} by number or buyer...`}
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <select className="input sm:w-48" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="">All statuses</option>
          <option value="draft">Draft</option>
          <option value="submitted">Submitted</option>
          <option value="approved">Approved</option>
          <option value="issued">Issued</option>
          <option value="revised">Revised</option>
          <option value="cancelled">Cancelled</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : docs.length === 0 ? (
        <EmptyState
          title={`No ${title.toLowerCase()} found`}
          description="Create a new document or adjust your search filters."
          action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Create first</button>}
        />
      ) : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Document</th>
                  <th>Buyer</th>
                  <th>Date</th>
                  <th>Incoterm</th>
                  <th className="text-right">Grand Total</th>
                  <th>Status</th>
                  <th className="text-right">Actions</th>
                </tr>
              </thead>
              <tbody>
                {docs.map((doc) => (
                  <tr key={doc.id} className="cursor-pointer" onClick={() => setSelected(doc)}>
                    <td>
                      <div className="flex items-center gap-2">
                        <span className="font-mono text-xs font-semibold text-brand-700 dark:text-brand-300">{doc.number}</span>
                        <span className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500 dark:bg-slate-800">v{doc.revision}</span>
                      </div>
                    </td>
                    <td className="font-medium">{doc.buyer_name_snapshot}</td>
                    <td className="text-xs text-slate-500">{doc.date}</td>
                    <td>
                      <span className="rounded-md bg-slate-100 px-2 py-0.5 text-xs font-medium text-slate-700 dark:bg-slate-800 dark:text-slate-300">{doc.incoterm}</span>
                    </td>
                    <td className="text-right font-semibold text-slate-900 dark:text-white">{fmtMoney(doc.grand_total, doc.currency)}</td>
                    <td><StatusBadge status={doc.status} /></td>
                    <td className="text-right" onClick={(e) => e.stopPropagation()}>
                      <div className="inline-flex items-center gap-2">
                        <button className="btn-ghost px-2 py-1 text-xs" onClick={() => setSelected(doc)}>
                          <Eye className="h-3.5 w-3.5" /> Inspect
                        </button>
                        <a
                          href={`/api/v1/${endpoint}/${doc.id}/pdf`}
                          target="_blank"
                          rel="noreferrer"
                          className="btn-ghost px-2 py-1 text-xs"
                        >
                          <ExternalLink className="h-3.5 w-3.5" /> PDF
                        </a>
                      </div>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      {/* Slide-Over Document Inspector */}
      <SlideOver
        open={Boolean(selected)}
        title={selected ? `${selected.number} (Rev ${selected.revision})` : ""}
        subtitle={selected ? `${selected.buyer_name_snapshot} · ${selected.date}` : undefined}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div className="space-y-6">
            <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-800/50">
              <p className="mb-3 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Approval Workflow</p>
              <ProgressStepper steps={WORKFLOW_STEPS} current={selected.status} />
            </div>

            {/* Workflow Actions */}
            <div className="flex flex-wrap gap-2">
              {selected.status === "draft" && (
                <button className="btn-primary" onClick={() => runAction(selected.id, "submit")}>Submit for approval</button>
              )}
              {selected.status === "submitted" && (
                <>
                  <button className="btn-primary" onClick={() => runAction(selected.id, "approve")}>Approve</button>
                  <button
                    className="btn-danger"
                    onClick={() => {
                      const reason = window.prompt("Rejection reason:");
                      if (reason) runAction(selected.id, "reject", { reason });
                    }}
                  >
                    Reject
                  </button>
                </>
              )}
              {selected.status === "approved" && (
                <button className="btn-primary" onClick={() => runAction(selected.id, "issue")}>Issue Document</button>
              )}
              {canRevise && (selected.status === "approved" || selected.status === "issued") && (
                <button className="btn-secondary" onClick={() => runAction(selected.id, "revise", {}, "New revision created.")}>Create Revision</button>
              )}
              {convertLabel && (selected.status === "approved" || selected.status === "issued") && (
                <button className="btn-primary" onClick={() => runAction(selected.id, "convert", {}, `${convertLabel} created.`)}>
                  {convertLabel} <ArrowRight className="h-4 w-4" />
                </button>
              )}
              <a href={`/api/v1/${endpoint}/${selected.id}/pdf`} target="_blank" rel="noreferrer" className="btn-secondary">
                <ExternalLink className="h-4 w-4" /> Open PDF
              </a>
            </div>

            {/* Buyer Snapshot */}
            <div className="grid grid-cols-2 gap-3 text-sm">
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Buyer Snapshot</p>
                <p className="mt-1 font-semibold">{selected.buyer_name_snapshot}</p>
                <p className="mt-0.5 text-xs text-slate-500">{selected.buyer_address_snapshot || "No address captured"}</p>
              </div>
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <p className="text-[10px] font-semibold uppercase tracking-wider text-slate-400">Terms</p>
                <p className="mt-1 font-semibold">{selected.incoterm} · {selected.currency}</p>
                <p className="mt-0.5 text-xs text-slate-500">Status: <span className="capitalize">{selected.status}</span></p>
              </div>
            </div>

            {/* Line Items */}
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Line Items ({selected.lines.length})</p>
              <div className="overflow-hidden rounded-xl border border-slate-200 dark:border-slate-800">
                <table className="w-full text-left text-xs">
                  <thead className="bg-slate-50 dark:bg-slate-800/60">
                    <tr>
                      <th className="px-3 py-2 font-semibold text-slate-500">Item</th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-500">Qty</th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-500">Price</th>
                      <th className="px-3 py-2 text-right font-semibold text-slate-500">Amount</th>
                    </tr>
                  </thead>
                  <tbody className="divide-y divide-slate-100 dark:divide-slate-800">
                    {selected.lines.map((l) => (
                      <tr key={l.id}>
                        <td className="px-3 py-2.5">
                          <p className="font-medium text-slate-900 dark:text-white">{l.name_snapshot}</p>
                          <p className="font-mono text-[10px] text-slate-400">{l.sku_snapshot}{l.hs_code_snapshot ? ` · HS ${l.hs_code_snapshot}` : ""}</p>
                        </td>
                        <td className="px-3 py-2.5 text-right tabular-nums">{l.quantity}</td>
                        <td className="px-3 py-2.5 text-right tabular-nums">{fmtMoney(l.unit_price)}</td>
                        <td className="px-3 py-2.5 text-right font-semibold tabular-nums">{fmtMoney(l.line_amount)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>

            {/* Totals Summary */}
            <div className="rounded-xl bg-slate-50 p-4 text-sm dark:bg-slate-800/50">
              <div className="flex justify-between py-1 text-slate-600 dark:text-slate-300">
                <span>Subtotal</span><span className="tabular-nums">{fmtMoney(selected.subtotal, selected.currency)}</span>
              </div>
              <div className="flex justify-between py-1 text-slate-600 dark:text-slate-300">
                <span>Discount</span><span className="tabular-nums">-{fmtMoney(selected.discount || 0, selected.currency)}</span>
              </div>
              <div className="flex justify-between py-1 text-slate-600 dark:text-slate-300">
                <span>Freight</span><span className="tabular-nums">{fmtMoney(selected.freight || 0, selected.currency)}</span>
              </div>
              <div className="mt-2 flex justify-between border-t border-slate-200 pt-2 text-base font-bold text-slate-900 dark:border-slate-700 dark:text-white">
                <span>Grand Total</span><span className="tabular-nums">{fmtMoney(selected.grand_total, selected.currency)}</span>
              </div>
              {selected.amount_in_words && (
                <p className="mt-2 text-xs italic text-slate-500">{selected.amount_in_words}</p>
              )}
            </div>
          </div>
        )}
      </SlideOver>

      {/* Comfortable Create Modal */}
      <Modal
        open={open}
        title={`New ${title.replace(/s$/, "")}`}
        subtitle="Preview updates live; final amounts are calculated and locked by the server."
        onClose={() => setOpen(false)}
        wide
      >
        <form onSubmit={create} className="space-y-5">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="label">Buyer</label>
              <select className="input" required value={buyerId} onChange={(e) => setBuyerId(e.target.value)}>
                <option value="">Select buyer...</option>
                {buyers.map((b) => (
                  <option key={b.id} value={b.id}>{b.name}</option>
                ))}
              </select>
            </div>
            <div><label className="label">Date</label><input className="input" type="date" required value={date} onChange={(e) => setDate(e.target.value)} /></div>
            <div>
              <label className="label">Incoterm</label>
              <select className="input" value={incoterm} onChange={(e) => setIncoterm(e.target.value)}>
                {INCOTERMS.map((i) => <option key={i} value={i}>{i}</option>)}
              </select>
            </div>
          </div>

          <div className="grid grid-cols-3 gap-4">
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></div>
            <div><label className="label">Freight</label><input className="input" type="number" step="0.01" value={freight} onChange={(e) => setFreight(e.target.value)} /></div>
            <div><label className="label">Discount</label><input className="input" type="number" step="0.01" value={discount} onChange={(e) => setDiscount(e.target.value)} /></div>
          </div>

          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="label mb-0">Line Items</label>
              <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setLines([...lines, { product: "", quantity: "1", unit_price: "0" }])}>
                + Add line
              </button>
            </div>
            <div className="space-y-2.5">
              {lines.map((line, idx) => (
                <div key={idx} className="grid grid-cols-12 items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/50 p-2 dark:border-slate-800 dark:bg-slate-800/30">
                  <select
                    className="input col-span-6"
                    required
                    value={line.product}
                    onChange={(e) => {
                      const prod = products.find((p) => p.id === e.target.value);
                      const next = [...lines];
                      next[idx] = { ...line, product: e.target.value, unit_price: prod?.selling_price || line.unit_price };
                      setLines(next);
                    }}
                  >
                    <option value="">Select product...</option>
                    {products.map((p) => (
                      <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>
                    ))}
                  </select>
                  <input className="input col-span-2" type="number" step="0.0001" placeholder="Qty" value={line.quantity} onChange={(e) => { const n = [...lines]; n[idx] = { ...line, quantity: e.target.value }; setLines(n); }} />
                  <input className="input col-span-3" type="number" step="0.01" placeholder="Price" value={line.unit_price} onChange={(e) => { const n = [...lines]; n[idx] = { ...line, unit_price: e.target.value }; setLines(n); }} />
                  <button type="button" className="col-span-1 flex justify-center rounded-lg p-1.5 text-slate-400 hover:bg-rose-50 hover:text-rose-600" onClick={() => setLines(lines.filter((_, i) => i !== idx))}>
                    <Trash2 className="h-4 w-4" />
                  </button>
                </div>
              ))}
            </div>
          </div>

          <div>
            <label className="label">Notes (optional)</label>
            <textarea className="input" rows={2} value={notes} onChange={(e) => setNotes(e.target.value)} placeholder="Delivery terms, packing instructions..." />
          </div>

          <div className="flex flex-col gap-3 rounded-xl bg-indigo-50/70 p-4 sm:flex-row sm:items-center sm:justify-between dark:bg-indigo-950/30">
            <div className="text-xs text-slate-600 dark:text-slate-300">
              <span>Estimated total (server verifies on save)</span>
              <p className="text-xl font-bold tabular-nums text-brand-700 dark:text-brand-300">{fmtMoney(previewTotal, currency)}</p>
            </div>
            <div className="flex gap-2">
              <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
              <button type="submit" className="btn-primary">Create Document</button>
            </div>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
