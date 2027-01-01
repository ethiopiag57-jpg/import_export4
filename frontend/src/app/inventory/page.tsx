"use client";
import React, { useEffect, useState } from "react";
import { Boxes, Calculator, Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface BalanceRow {
  product_id: string;
  sku: string;
  name: string;
  unit: string;
  on_hand: string;
  reserved: string;
  on_hold: string;
  available: string;
  weighted_avg_cost: string;
  stock_value: string;
  reorder_point: string;
  needs_reorder: boolean;
}
interface Warehouse { id: string; code: string; name: string; }
interface TaxEstimate {
  cif_value: string;
  non_recoverable_total: string;
  recoverable_credit_total: string;
  total_paid_at_customs: string;
  breakdown: { tax: string; rate_pct: string; base: string; amount: string; recoverable: boolean; source_document: string }[];
}

export default function InventoryPage() {
  const [balances, setBalances] = useState<BalanceRow[]>([]);
  const [warehouses, setWarehouses] = useState<Warehouse[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [cif, setCif] = useState("1000000");
  const [hsCode, setHsCode] = useState("");
  const [estimate, setEstimate] = useState<TaxEstimate | null>(null);
  const [moveOpen, setMoveOpen] = useState(false);
  const [moveForm, setMoveForm] = useState({ product: "", warehouse: "", move_type: "goods_receipt", qty_delta: "100", unit_cost: "0", reason: "" });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<BalanceRow[]>("stock-moves/balances"),
      api.get<PagedResponse<Warehouse>>("warehouses"),
    ])
      .then(([b, w]) => {
        setBalances(b);
        setWarehouses(unwrapList(w));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const calcTax = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      setEstimate(await api.post<TaxEstimate>("tax-rules/estimate", { cif_value: cif, country_code: "ET", hs_code: hsCode }));
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const submitMove = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("stock-moves", { ...moveForm, move_date: new Date().toISOString().slice(0, 10) });
      setMoveOpen(false);
      setSuccess("Stock movement recorded in ledger.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const totalValue = balances.reduce((s, r) => s + Number(r.stock_value || 0), 0);
  const reorderCount = balances.filter((r) => r.needs_reorder).length;

  return (
    <AppShell>
      <PageHeader
        title="Inventory & Import Tax"
        subtitle="Immutable movement ledger, weighted average valuation, and dated customs tax estimator"
        actions={
          <button
            className="btn-primary"
            onClick={() => {
              setMoveOpen(true);
              setMoveForm((f) => ({
                ...f,
                product: f.product || balances[0]?.product_id || "",
                warehouse: f.warehouse || warehouses[0]?.id || "",
              }));
            }}
          >
            <Plus className="h-4 w-4" /> Record Stock Move
          </button>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {/* KPI Strip */}
      <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
        <div className="card p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Tracked SKUs</p>
          <p className="mt-1 text-2xl font-bold tabular-nums">{balances.length}</p>
        </div>
        <div className="card p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Total Stock Value</p>
          <p className="mt-1 text-2xl font-bold tabular-nums">{fmtMoney(totalValue)}</p>
        </div>
        <div className="card p-4">
          <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Below Reorder Point</p>
          <p className={`mt-1 text-2xl font-bold tabular-nums ${reorderCount > 0 ? "text-rose-600" : "text-emerald-600"}`}>{reorderCount}</p>
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : balances.length === 0 ? (
        <EmptyState title="No stock balances yet" icon={<Boxes className="h-5 w-5" />} />
      ) : (
        <div className="card mb-6 overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th className="text-right">On Hand</th>
                  <th className="text-right">Reserved</th>
                  <th className="text-right">On Hold</th>
                  <th className="text-right">Available</th>
                  <th className="text-right">Avg Cost</th>
                  <th className="text-right">Stock Value</th>
                  <th>Reorder</th>
                </tr>
              </thead>
              <tbody>
                {balances.map((r) => (
                  <tr key={r.product_id}>
                    <td>
                      <p className="font-semibold text-slate-900 dark:text-white">{r.name}</p>
                      <p className="font-mono text-xs text-slate-400">{r.sku} · {r.unit}</p>
                    </td>
                    <td className="text-right">{r.on_hand}</td>
                    <td className="text-right text-slate-500">{r.reserved}</td>
                    <td className="text-right text-slate-500">{r.on_hold}</td>
                    <td className="text-right font-bold text-slate-900 dark:text-white">{r.available}</td>
                    <td className="text-right">{fmtMoney(r.weighted_avg_cost)}</td>
                    <td className="text-right font-semibold">{fmtMoney(r.stock_value)}</td>
                    <td>
                      {r.needs_reorder ? (
                        <span className="rounded-full bg-rose-50 px-2.5 py-0.5 text-xs font-semibold text-rose-700">Reorder ({r.reorder_point})</span>
                      ) : (
                        <span className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-700">Healthy</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <div className="card p-6">
        <div className="mb-4 flex items-center gap-2">
          <Calculator className="h-4 w-4 text-brand-600" />
          <h2 className="text-base font-semibold">Import Tax Estimator (Dated Rules — Confirm with Customs)</h2>
        </div>
        <form onSubmit={calcTax} className="mb-5 flex flex-wrap items-end gap-3">
          <div>
            <label className="label">CIF Value (Local)</label>
            <input className="input w-48" type="number" step="0.01" required value={cif} onChange={(e) => setCif(e.target.value)} />
          </div>
          <div>
            <label className="label">HS Code (optional)</label>
            <input className="input w-40" value={hsCode} onChange={(e) => setHsCode(e.target.value)} placeholder="e.g. 090111" />
          </div>
          <button type="submit" className="btn-primary">Calculate Taxes</button>
        </form>
        {estimate && (
          <div className="space-y-4">
            <div className="overflow-hidden rounded-xl border border-slate-200 dark:border-slate-800">
              <table className="data-table">
                <thead><tr><th>Tax</th><th>Rate</th><th className="text-right">Base</th><th className="text-right">Amount</th><th>Treatment</th><th>Source</th></tr></thead>
                <tbody>
                  {estimate.breakdown.map((b) => (
                    <tr key={b.tax}>
                      <td className="font-medium">{b.tax}</td>
                      <td>{b.rate_pct}%</td>
                      <td className="text-right">{fmtMoney(b.base)}</td>
                      <td className="text-right font-semibold">{fmtMoney(b.amount)}</td>
                      <td className="text-xs">{b.recoverable ? "Recoverable Credit" : "Stock Cost"}</td>
                      <td className="text-xs text-slate-500">{b.source_document}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div className="rounded-xl bg-slate-50 p-3.5 text-sm dark:bg-slate-800/50">
                <p className="text-xs text-slate-500">Stock Cost Additions</p>
                <p className="mt-0.5 text-lg font-bold tabular-nums">{fmtMoney(estimate.non_recoverable_total)}</p>
              </div>
              <div className="rounded-xl bg-emerald-50/70 p-3.5 text-sm dark:bg-emerald-950/30">
                <p className="text-xs text-emerald-700 dark:text-emerald-300">Recoverable Tax Credit</p>
                <p className="mt-0.5 text-lg font-bold tabular-nums text-emerald-900 dark:text-emerald-200">{fmtMoney(estimate.recoverable_credit_total)}</p>
              </div>
              <div className="rounded-xl bg-indigo-50/70 p-3.5 text-sm dark:bg-indigo-950/30">
                <p className="text-xs text-brand-700 dark:text-brand-300">Total Paid at Customs</p>
                <p className="mt-0.5 text-lg font-bold tabular-nums text-brand-900 dark:text-brand-200">{fmtMoney(estimate.total_paid_at_customs)}</p>
              </div>
            </div>
          </div>
        )}
      </div>

      <Modal open={moveOpen} title="Record Stock Move" subtitle="Moves are immutable; negative stock is blocked by the server." onClose={() => setMoveOpen(false)}>
        <form onSubmit={submitMove} className="space-y-4">
          <div>
            <label className="label">Product</label>
            <select className="input" required value={moveForm.product} onChange={(e) => setMoveForm({ ...moveForm, product: e.target.value })}>
              <option value="">Select product...</option>
              {balances.map((b) => <option key={b.product_id} value={b.product_id}>{b.sku} — {b.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Warehouse</label>
              <select className="input" required value={moveForm.warehouse} onChange={(e) => setMoveForm({ ...moveForm, warehouse: e.target.value })}>
                <option value="">Select warehouse...</option>
                {warehouses.map((w) => <option key={w.id} value={w.id}>{w.code} — {w.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Move Type</label>
              <select className="input" value={moveForm.move_type} onChange={(e) => setMoveForm({ ...moveForm, move_type: e.target.value })}>
                <option value="goods_receipt">Goods Receipt (+)</option>
                <option value="issue">Issue / Shipment (-)</option>
                <option value="quality_hold">Quality Hold</option>
                <option value="damage">Damage (-)</option>
                <option value="adjustment">Adjustment</option>
              </select>
            </div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Quantity</label><input className="input" type="number" step="0.0001" required value={moveForm.qty_delta} onChange={(e) => setMoveForm({ ...moveForm, qty_delta: e.target.value })} /></div>
            <div><label className="label">Unit Cost</label><input className="input" type="number" step="0.01" value={moveForm.unit_cost} onChange={(e) => setMoveForm({ ...moveForm, unit_cost: e.target.value })} /></div>
          </div>
          <div><label className="label">Reason</label><input className="input" required value={moveForm.reason} onChange={(e) => setMoveForm({ ...moveForm, reason: e.target.value })} placeholder="e.g. Opening stock or container load" /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setMoveOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Post Move</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
