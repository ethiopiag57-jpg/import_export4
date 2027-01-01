"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface RFQRow { id: string; number: string; mode: string; origin: string; destination: string; status: string; quotation_count: number; }
interface CompareRow {
  id: string;
  rfq_number: string;
  provider_name: string;
  base_freight: string;
  handling_charges: string;
  total_amount: string;
  currency: string;
  transit_days: number;
  free_days: number;
  is_lowest_cost: boolean;
  is_shortest_transit: boolean;
  is_longest_free_time: boolean;
  selected: boolean;
  selection_reason: string;
}

export default function FreightPage() {
  const [tab, setTab] = useState<"rfqs" | "compare">("rfqs");
  const [rfqs, setRfqs] = useState<RFQRow[]>([]);
  const [compareRows, setCompareRows] = useState<CompareRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [rfqForm, setRfqForm] = useState({ mode: "sea_fcl", origin: "", destination: "", cargo_weight_kg: "0", cargo_cbm: "0", container_type: "40HC" });
  const [selectTarget, setSelectTarget] = useState<CompareRow | null>(null);
  const [reason, setReason] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<RFQRow>>("freight-rfqs").catch(() => ({ results: [] } as unknown as PagedResponse<RFQRow>)),
      api.get<CompareRow[]>("freight-quotations/compare").catch(() => []),
    ])
      .then(([r, c]) => { setRfqs(unwrapList(r)); setCompareRows(Array.isArray(c) ? c : []); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const createRfq = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("freight-rfqs", rfqForm);
      setSuccess("Freight RFQ created.");
      setOpen(false);
      setRfqForm({ mode: "sea_fcl", origin: "", destination: "", cargo_weight_kg: "0", cargo_cbm: "0", container_type: "40HC" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const selectQuote = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selectTarget) return;
    setError("");
    try {
      await api.post(`freight-quotations/${selectTarget.id}/select`, { reason });
      setSuccess(`Selected ${selectTarget.provider_name}.`);
      setSelectTarget(null);
      setReason("");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Freight RFQs & Costs"
        subtitle="Request freight quotes, compare providers side-by-side, and track estimated vs actual variance"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>New Freight RFQ</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "rfqs", label: "Freight RFQs", count: rfqs.length },
          { key: "compare", label: "Quotation Comparison", count: compareRows.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? <LoadingState /> : tab === "rfqs" ? (
        rfqs.length === 0 ? <EmptyState title="No freight RFQs yet" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Number</th><th>Mode</th><th>Route</th><th>Quotes</th><th>Status</th><th className="text-right">Action</th></tr></thead>
              <tbody>
                {rfqs.map((r) => (
                  <tr key={r.id}>
                    <td className="font-mono text-xs font-semibold">{r.number}</td>
                    <td className="uppercase text-xs">{r.mode}</td>
                    <td className="text-xs">{r.origin} → {r.destination}</td>
                    <td>{r.quotation_count}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td className="text-right">
                      {r.status === "draft" && (
                        <button className="text-xs font-medium text-brand-600 hover:underline" onClick={async () => { await api.post(`freight-rfqs/${r.id}/issue`); setSuccess("RFQ issued."); load(); }}>Issue</button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : compareRows.length === 0 ? (
        <EmptyState title="No freight quotations submitted yet" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>RFQ</th><th>Provider</th><th className="text-right">Total</th><th>Transit</th><th>Free Days</th><th>Highlights</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {compareRows.map((q) => (
                <tr key={q.id}>
                  <td className="font-mono text-xs">{q.rfq_number}</td>
                  <td className="font-semibold">{q.provider_name}{q.selected ? " ★" : ""}</td>
                  <td className="text-right font-semibold">{fmtMoney(q.total_amount, q.currency)}</td>
                  <td>{q.transit_days}d</td>
                  <td>{q.free_days}d</td>
                  <td className="space-x-1 text-[11px]">
                    {q.is_lowest_cost && <span className="rounded bg-emerald-100 px-1.5 py-0.5 text-emerald-700">Lowest</span>}
                    {q.is_shortest_transit && <span className="rounded bg-blue-100 px-1.5 py-0.5 text-blue-700">Fastest</span>}
                    {q.is_longest_free_time && <span className="rounded bg-violet-100 px-1.5 py-0.5 text-violet-700">Best Free Time</span>}
                  </td>
                  <td className="text-right">
                    {!q.selected && (
                      <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => setSelectTarget(q)}>Select</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="New Freight RFQ" onClose={() => setOpen(false)}>
        <form onSubmit={createRfq} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Mode</label>
              <select className="input" value={rfqForm.mode} onChange={(e) => setRfqForm({ ...rfqForm, mode: e.target.value })}>
                <option value="sea_fcl">Sea FCL</option><option value="sea_lcl">Sea LCL</option><option value="air">Air</option><option value="rail">Railway</option><option value="road">Road</option><option value="multimodal">Multimodal</option>
              </select>
            </div>
            <div><label className="label">Container Type</label><input className="input" value={rfqForm.container_type} onChange={(e) => setRfqForm({ ...rfqForm, container_type: e.target.value })} /></div>
            <div><label className="label">Origin</label><input className="input" required value={rfqForm.origin} onChange={(e) => setRfqForm({ ...rfqForm, origin: e.target.value })} placeholder="Shanghai" /></div>
            <div><label className="label">Destination</label><input className="input" required value={rfqForm.destination} onChange={(e) => setRfqForm({ ...rfqForm, destination: e.target.value })} placeholder="Djibouti" /></div>
            <div><label className="label">Cargo Weight (kg)</label><input className="input" type="number" step="0.01" value={rfqForm.cargo_weight_kg} onChange={(e) => setRfqForm({ ...rfqForm, cargo_weight_kg: e.target.value })} /></div>
            <div><label className="label">Cargo Volume (CBM)</label><input className="input" type="number" step="0.01" value={rfqForm.cargo_cbm} onChange={(e) => setRfqForm({ ...rfqForm, cargo_cbm: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create RFQ</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(selectTarget)} title={`Select ${selectTarget?.provider_name || ""}`} onClose={() => setSelectTarget(null)}>
        <form onSubmit={selectQuote} className="space-y-4">
          <div>
            <label className="label">Selection Reason (required)</label>
            <textarea className="input" rows={3} required value={reason} onChange={(e) => setReason(e.target.value)} placeholder="Best balance of transit time, free days, and cost" />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setSelectTarget(null)}>Cancel</button>
            <button type="submit" className="btn-primary">Confirm Selection</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
