"use client";
import React, { useCallback, useEffect, useState } from "react";
import { Package, Pencil, Plus, Search } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface Product {
  id: string;
  sku: string;
  name: string;
  category: string;
  hs_code: string;
  unit: string;
  net_wt: string;
  gross_wt: string;
  cbm: string;
  cost: string;
  packing_cost: string;
  selling_price: string;
  currency: string;
  margin_pct: string;
  reorder_point: string;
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
  const [form, setForm] = useState({
    sku: "", name: "", category: "", hs_code: "", unit: "KG",
    net_wt: "0", gross_wt: "0", cbm: "0", cost: "0", packing_cost: "0", selling_price: "0", currency: "USD",
  });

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
    setForm({ sku: "", name: "", category: "", hs_code: "", unit: "KG", net_wt: "0", gross_wt: "0", cbm: "0", cost: "0", packing_cost: "0", selling_price: "0", currency: "USD" });
    setOpen(true);
  };

  const openEdit = (p: Product) => {
    setEditing(p);
    setForm({
      sku: p.sku, name: p.name, category: p.category || "", hs_code: p.hs_code || "", unit: p.unit,
      net_wt: p.net_wt, gross_wt: p.gross_wt, cbm: p.cbm, cost: p.cost, packing_cost: p.packing_cost, selling_price: p.selling_price, currency: p.currency,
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
        subtitle="Master SKUs, packaging weights, CBM, landed/packing costs, and live margins"
        badge={`${items.length} SKUs`}
        actions={<button className="btn-primary" onClick={openNew}><Plus className="h-4 w-4" /> New Product</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="card mb-5 p-4">
        <div className="relative max-w-md">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input pl-10" placeholder="Search SKU, product name, or HS code..." value={search} onChange={(e) => setSearch(e.target.value)} />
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
                  <th>HS Code</th>
                  <th>Weights / CBM</th>
                  <th className="text-right">Cost</th>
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
                      </td>
                      <td className="text-xs text-slate-500">
                        {p.net_wt}/{p.gross_wt} kg · {p.cbm} CBM
                      </td>
                      <td className="text-right">{fmtMoney(p.cost, p.currency)}</td>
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

      <Modal open={open} title={editing ? "Edit Product" : "New Product"} subtitle="Photo upload is optional on edit; existing photo stays attached." onClose={() => setOpen(false)} wide>
        <form onSubmit={save} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className="label">SKU</label><input className="input" required value={form.sku} onChange={(e) => setForm({ ...form, sku: e.target.value })} /></div>
            <div className="sm:col-span-2"><label className="label">Name</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3 sm:grid-cols-4">
            <div><label className="label">Category</label><input className="input" value={form.category} onChange={(e) => setForm({ ...form, category: e.target.value })} /></div>
            <div><label className="label">HS Code</label><input className="input" value={form.hs_code} onChange={(e) => setForm({ ...form, hs_code: e.target.value })} /></div>
            <div><label className="label">Unit</label><input className="input" value={form.unit} onChange={(e) => setForm({ ...form, unit: e.target.value })} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })} /></div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Net Wt (kg)</label><input className="input" type="number" step="0.0001" value={form.net_wt} onChange={(e) => setForm({ ...form, net_wt: e.target.value })} /></div>
            <div><label className="label">Gross Wt (kg)</label><input className="input" type="number" step="0.0001" value={form.gross_wt} onChange={(e) => setForm({ ...form, gross_wt: e.target.value })} /></div>
            <div><label className="label">CBM</label><input className="input" type="number" step="0.000001" value={form.cbm} onChange={(e) => setForm({ ...form, cbm: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Cost</label><input className="input" type="number" step="0.01" value={form.cost} onChange={(e) => setForm({ ...form, cost: e.target.value })} /></div>
            <div><label className="label">Packing Cost</label><input className="input" type="number" step="0.01" value={form.packing_cost} onChange={(e) => setForm({ ...form, packing_cost: e.target.value })} /></div>
            <div><label className="label">Selling Price</label><input className="input" type="number" step="0.01" value={form.selling_price} onChange={(e) => setForm({ ...form, selling_price: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Product</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
