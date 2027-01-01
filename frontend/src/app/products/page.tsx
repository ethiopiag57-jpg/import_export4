"use client";
import React, { useCallback, useEffect, useState } from "react";
import Link from "next/link";
import { Package, Pencil, Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";
import { TRADE_COUNTRIES, TRADE_CURRENCIES } from "@/lib/companyOptions";

const UNITS = ["PCS", "KG", "MT", "CTN", "BOX", "BAG", "SET", "LTR", "MTR", "SQM", "CBM", "DOZ", "ROLL"];

interface Product {
  id: string;
  sku: string;
  name: string;
  description: string;
  category: string;
  hs_code: string;
  hs_code_bd: string;
  country_of_origin: string;
  package_dimensions: string;
  moq: string;
  certificates_notes: string;
  unit: string;
  net_wt: string;
  gross_wt: string;
  cbm: string;
  cost: string;
  packing_cost: string;
  selling_price: string;
  currency: string;
  incentive_pct: string;
  avg_daily_use: string;
  lead_time_days: number;
  safety_stock: string;
  total_cost: string;
  margin_amount: string;
  margin_pct: string;
  reorder_point: string;
  is_active: boolean;
  version: number;
}

export default function ProductsPage() {
  const [items, setItems] = useState<Product[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Product | null>(null);

  const emptyForm = {
    sku: "",
    name: "",
    description: "",
    category: "",
    hs_code: "",
    hs_code_bd: "",
    country_of_origin: "ET",
    package_dimensions: "",
    moq: "1",
    certificates_notes: "",
    unit: "KG",
    net_wt: "0",
    gross_wt: "0",
    cbm: "0",
    cost: "0",
    packing_cost: "0",
    selling_price: "0",
    currency: "USD",
    incentive_pct: "0",
    avg_daily_use: "0",
    lead_time_days: 0,
    safety_stock: "0",
  };
  const [form, setForm] = useState(emptyForm);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = search ? `?search=${encodeURIComponent(search)}` : "";
      setItems(unwrapList(await api.get<PagedResponse<Product>>(`products${qs}`)));
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setLoading(false);
    }
  }, [search]);

  useEffect(() => {
    load();
  }, [load]);

  const openNew = () => {
    setEditing(null);
    setForm(emptyForm);
    setOpen(true);
  };

  const openEdit = (p: Product) => {
    setEditing(p);
    setForm({
      sku: p.sku,
      name: p.name,
      description: p.description || "",
      category: p.category || "",
      hs_code: p.hs_code || "",
      hs_code_bd: p.hs_code_bd || "",
      country_of_origin: p.country_of_origin || "",
      package_dimensions: p.package_dimensions || "",
      moq: p.moq || "1",
      certificates_notes: p.certificates_notes || "",
      unit: p.unit || "KG",
      net_wt: p.net_wt,
      gross_wt: p.gross_wt,
      cbm: p.cbm,
      cost: p.cost,
      packing_cost: p.packing_cost,
      selling_price: p.selling_price,
      currency: p.currency || "USD",
      incentive_pct: p.incentive_pct || "0",
      avg_daily_use: p.avg_daily_use || "0",
      lead_time_days: p.lead_time_days || 0,
      safety_stock: p.safety_stock || "0",
    });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      if (editing) {
        await api.patch(`products/${editing.id}`, { ...form, version: editing.version });
        setSuccess("Product updated.");
      } else {
        await api.post("products", form);
        setSuccess("Product created.");
      }
      setOpen(false);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Products & HS Codes"
        subtitle="Master SKUs, origin, HS tariff codes, dimensions, weights, CBM, inventory planning, and live margins"
        badge={`${items.length} SKUs`}
        actions={
          <div className="flex gap-2">
            <Link href="/products/hs-codes" className="btn-secondary">Manage HS Codes</Link>
            <button className="btn-primary" onClick={openNew}><Plus className="h-4 w-4" /> New Product</button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="card mb-5 p-4">
        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input pl-10" placeholder="Search SKU, product name, category, or HS code..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
      </div>

      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState title="No products yet" description="Add your first product SKU." icon={<Package className="h-5 w-5" />} />
      ) : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Product</th>
                  <th>HS / Origin</th>
                  <th>Weights / CBM / MOQ</th>
                  <th className="text-right">Total Cost</th>
                  <th className="text-right">Price</th>
                  <th>Margin</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => {
                  const m = Number(p.margin_pct);
                  return (
                    <tr key={p.id}>
                      <td>
                        <p className="font-semibold text-slate-900 dark:text-white">{p.name}</p>
                        <p className="font-mono text-xs text-slate-400">{p.sku} · {p.category || "Uncategorized"} · {p.unit}</p>
                      </td>
                      <td>
                        <span className="rounded bg-slate-100 px-2 py-0.5 font-mono text-xs dark:bg-slate-800">{p.hs_code || "—"}</span>
                        {p.country_of_origin && <span className="ml-1.5 font-mono text-[11px] text-slate-400">{p.country_of_origin}</span>}
                      </td>
                      <td className="text-xs text-slate-500">
                        <div>{p.net_wt}/{p.gross_wt} kg · {p.cbm} CBM</div>
                        <div className="text-[11px] text-slate-400">MOQ: {p.moq || "1"}{p.package_dimensions ? ` · ${p.package_dimensions}` : ""}</div>
                      </td>
                      <td className="text-right">{fmtMoney(p.total_cost || p.cost, p.currency)}</td>
                      <td className="text-right font-semibold">{fmtMoney(p.selling_price, p.currency)}</td>
                      <td>
                        <span className={`inline-flex rounded-full px-2.5 py-0.5 text-xs font-semibold ${m >= 15 ? "bg-emerald-50 text-emerald-700" : m >= 5 ? "bg-amber-50 text-amber-700" : "bg-rose-50 text-rose-700"}`}>
                          {p.margin_pct}%
                        </span>
                      </td>
                      <td className="text-right">
                        <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => openEdit(p)}>
                          <Pencil className="h-3.5 w-3.5" /> Edit
                        </button>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={open} title={editing ? `Edit Product — ${editing.sku}` : "New Product"} onClose={() => setOpen(false)} wide>
        <form onSubmit={save} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Identity &amp; Classification</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className="label">SKU *</label><input className="input font-mono" required value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} /></div>
              <div className="sm:col-span-2"><label className="label">Product Name *</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div className="sm:col-span-3"><label className="label">Description</label><textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
              <div><label className="label">Category</label><input className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></div>
              <div><label className="label">HS Code</label><input className="input font-mono" value={form.hs_code} onChange={(e) => setForm({ ...form, hs_code: e.target.value })} /></div>
              <div>
                <label className="label">Country of Origin</label>
                <select className="input" value={form.country_of_origin} onChange={(e) => setForm({ ...form, country_of_origin: e.target.value })}>
                  <option value="">— Select —</option>
                  {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div><label className="label">Secondary HS Code (BD/Alt)</label><input className="input font-mono" value={form.hs_code_bd} onChange={(e) => setForm({ ...form, hs_code_bd: e.target.value })} /></div>
              <div>
                <label className="label">Unit of Measure</label>
                <select className="input" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })}>
                  {UNITS.map((u) => <option key={u} value={u}>{u}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Currency</label>
                <select className="input" value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value })}>
                  {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Pricing &amp; Margin</p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
              <div><label className="label">Purchase Cost</label><input className="input" type="number" step="0.0001" value={form.cost} onChange={(e) => setForm({ ...form, cost: e.target.value })} /></div>
              <div><label className="label">Packing Cost</label><input className="input" type="number" step="0.0001" value={form.packing_cost} onChange={(e) => setForm({ ...form, packing_cost: e.target.value })} /></div>
              <div><label className="label">Selling Price</label><input className="input" type="number" step="0.0001" value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} /></div>
              <div><label className="label">Incentive %</label><input className="input" type="number" step="0.01" value={form.incentive_pct} onChange={(e) => setForm({ ...form, incentive_pct: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Weights, Dimensions &amp; Cargo</p>
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              <div><label className="label">Net Wt (kg)</label><input className="input" type="number" step="0.0001" value={form.net_wt} onChange={(e) => setForm({ ...form, net_wt: e.target.value })} /></div>
              <div><label className="label">Gross Wt (kg)</label><input className="input" type="number" step="0.0001" value={form.gross_wt} onChange={(e) => setForm({ ...form, gross_wt: e.target.value })} /></div>
              <div><label className="label">CBM</label><input className="input" type="number" step="0.000001" value={form.cbm} onChange={(e) => setForm({ ...form, cbm: e.target.value })} /></div>
              <div><label className="label">MOQ</label><input className="input" type="number" step="0.0001" value={form.moq} onChange={(e) => setForm({ ...form, moq: e.target.value })} /></div>
              <div><label className="label">Dimensions</label><input className="input" placeholder="60x40x50 cm" value={form.package_dimensions} onChange={(e) => setForm({ ...form, package_dimensions: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Inventory Planning &amp; Certificates</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className="label">Avg Daily Use</label><input className="input" type="number" step="0.0001" value={form.avg_daily_use} onChange={(e) => setForm({ ...form, avg_daily_use: e.target.value })} /></div>
              <div><label className="label">Lead Time (Days)</label><input className="input" type="number" min="0" value={form.lead_time_days} onChange={(e) => setForm({ ...form, lead_time_days: Number(e.target.value) || 0 })} /></div>
              <div><label className="label">Safety Stock</label><input className="input" type="number" step="0.0001" value={form.safety_stock} onChange={(e) => setForm({ ...form, safety_stock: e.target.value })} /></div>
              <div className="sm:col-span-3"><label className="label">Certificates &amp; Permit Notes</label><textarea className="input" rows={2} value={form.certificates_notes} onChange={(e) => setForm({ ...form, certificates_notes: e.target.value })} placeholder="Required quality/phytosanitary/inspection certificates..." /></div>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">{editing ? "Save Changes" : "Save Product"}</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
