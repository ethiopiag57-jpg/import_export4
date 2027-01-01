"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface ImportDashboard {
  total_requests: number;
  pending_approvals: number;
  approved_imports: number;
  active_orders: number;
  in_transit: number;
  arrived: number;
  customs_pending: number;
  customs_released: number;
  completed: number;
  total_import_value: string;
  estimated_import_costs: string;
  actual_import_costs: string;
}
interface ImportRow {
  id: string;
  number: string;
  supplier_name: string;
  department_name: string | null;
  currency: string;
  total_value: string;
  po_number: string | null;
  shipment_number: string | null;
  status: string;
  required_delivery_date: string | null;
}
interface CustomsRow {
  id: string;
  declaration_reference: string;
  declaration_date: string;
  customs_office: string;
  declared_value: string;
  assessment_amount: string;
  duties_and_taxes: string;
  currency: string;
  inspection_status: string;
  release_date: string | null;
}
interface Option { id: string; name: string; sku?: string; cost?: string; }

export default function ImportsPage() {
  const [tab, setTab] = useState<"requests" | "customs">("requests");
  const [dash, setDash] = useState<ImportDashboard | null>(null);
  const [requests, setRequests] = useState<ImportRow[]>([]);
  const [customs, setCustoms] = useState<CustomsRow[]>([]);
  const [suppliers, setSuppliers] = useState<Option[]>([]);
  const [products, setProducts] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);

  const [supplier, setSupplier] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [purpose, setPurpose] = useState("");
  const [product, setProduct] = useState("");
  const [qty, setQty] = useState("100");
  const [unitPrice, setUnitPrice] = useState("0");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<ImportDashboard>("imports/dashboard"),
      api.get<PagedResponse<ImportRow>>("import-requests"),
      api.get<PagedResponse<CustomsRow>>("customs-clearances"),
      api.get<PagedResponse<Option>>("partners?partner_type=supplier").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
      api.get<PagedResponse<Option>>("products").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
    ])
      .then(([d, reqs, cc, sups, prods]) => {
        setDash(d);
        setRequests(unwrapList(reqs));
        setCustoms(unwrapList(cc));
        setSuppliers(unwrapList(sups));
        setProducts(unwrapList(prods));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const act = async (path: string, msg: string, body: Record<string, unknown> = {}) => {
    setError("");
    try {
      await api.post(path, body);
      setSuccess(msg);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const createRequest = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("import-requests", {
        supplier,
        currency,
        purpose,
        lines: [{ product, quantity: qty, unit_price: unitPrice }],
      });
      setOpen(false);
      setSuccess("Import request created.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Import Management"
        subtitle="End-to-end import requests, approval workflow, shipment tracking, and customs clearance"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>New Import Request</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {dash && (
        <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
          <div className="card p-4"><p className="text-xs text-slate-500">Total Requests</p><p className="mt-1 text-2xl font-bold">{dash.total_requests}</p><p className="text-[11px] text-amber-600">{dash.pending_approvals} pending</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Active / In Transit</p><p className="mt-1 text-2xl font-bold">{dash.active_orders + dash.in_transit}</p><p className="text-[11px] text-slate-400">{dash.arrived} arrived</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Customs</p><p className="mt-1 text-2xl font-bold">{dash.customs_pending}</p><p className="text-[11px] text-emerald-600">{dash.customs_released} released</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Total Import Value</p><p className="mt-1 text-lg font-bold">{fmtMoney(dash.total_import_value)}</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Est. / Actual Costs</p><p className="mt-1 text-sm font-semibold">{fmtMoney(dash.estimated_import_costs)}</p><p className="text-xs text-slate-400">{fmtMoney(dash.actual_import_costs)} actual</p></div>
        </div>
      )}

      <Tabs
        items={[
          { key: "requests", label: "Import Requests", count: requests.length },
          { key: "customs", label: "Customs Clearances", count: customs.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? <LoadingState /> : tab === "requests" ? (
        requests.length === 0 ? <EmptyState title="No import requests yet" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Number</th><th>Supplier</th><th>PO / Shipment</th><th className="text-right">Value</th><th>Status</th><th className="text-right">Actions</th></tr></thead>
              <tbody>
                {requests.map((r) => (
                  <tr key={r.id}>
                    <td className="font-mono text-xs font-semibold">{r.number}</td>
                    <td className="font-medium">{r.supplier_name}</td>
                    <td className="text-xs text-slate-500">{r.po_number || "—"} / {r.shipment_number || "—"}</td>
                    <td className="text-right font-semibold">{fmtMoney(r.total_value, r.currency)}</td>
                    <td><StatusBadge status={r.status} /></td>
                    <td className="space-x-2 text-right text-xs">
                      {(r.status === "draft" || r.status === "returned") && (
                        <button className="font-medium text-brand-600 hover:underline" onClick={() => act(`import-requests/${r.id}/submit`, "Submitted for approval.")}>Submit</button>
                      )}
                      {r.status === "submitted" && (
                        <>
                          <button className="font-medium text-emerald-600 hover:underline" onClick={() => act(`import-requests/${r.id}/approve`, "Import request approved.")}>Approve</button>
                          <button className="font-medium text-amber-600 hover:underline" onClick={() => act(`import-requests/${r.id}/return-for-correction`, "Returned for correction.", { comment: "Please review details." })}>Return</button>
                        </>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : customs.length === 0 ? (
        <EmptyState title="No customs declarations recorded" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Declaration Ref</th><th>Office</th><th>Date</th><th className="text-right">Declared</th><th className="text-right">Duties & Taxes</th><th>Status</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {customs.map((c) => (
                <tr key={c.id}>
                  <td className="font-mono text-xs font-semibold">{c.declaration_reference}</td>
                  <td>{c.customs_office}</td>
                  <td className="text-xs">{c.declaration_date}</td>
                  <td className="text-right">{fmtMoney(c.declared_value, c.currency)}</td>
                  <td className="text-right font-semibold">{fmtMoney(c.duties_and_taxes, c.currency)}</td>
                  <td><StatusBadge status={c.inspection_status === "released" ? "delivered" : c.inspection_status} /></td>
                  <td className="text-right">
                    {c.inspection_status !== "released" && (
                      <button className="text-xs font-medium text-emerald-600 hover:underline" onClick={() => act(`customs-clearances/${c.id}/release`, "Shipment released from customs.")}>Mark Released</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="New Import Request" onClose={() => setOpen(false)}>
        <form onSubmit={createRequest} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div className="col-span-2">
              <label className="label">Supplier</label>
              <select className="input" required value={supplier} onChange={(e) => setSupplier(e.target.value)}>
                <option value="">Select supplier...</option>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div className="col-span-2">
              <label className="label">Product</label>
              <select className="input" required value={product} onChange={(e) => {
                setProduct(e.target.value);
                const found = products.find((p) => p.id === e.target.value);
                if (found?.cost) setUnitPrice(found.cost);
              }}>
                <option value="">Select product...</option>
                {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
              </select>
            </div>
            <div><label className="label">Quantity</label><input className="input" type="number" step="0.0001" required value={qty} onChange={(e) => setQty(e.target.value)} /></div>
            <div><label className="label">Unit Price</label><input className="input" type="number" step="0.01" required value={unitPrice} onChange={(e) => setUnitPrice(e.target.value)} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></div>
          </div>
          <div><label className="label">Purpose of Import</label><textarea className="input" rows={2} value={purpose} onChange={(e) => setPurpose(e.target.value)} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Request</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
