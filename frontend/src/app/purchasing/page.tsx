"use client";
import React, { useEffect, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface PurchaseOrder {
  id: string;
  number: string;
  supplier_name_snapshot: string;
  date: string;
  incoterm: string;
  currency: string;
  grand_total: string;
  status: string;
}
interface SupplierOffer {
  id: string;
  reference: string;
  supplier_name_snapshot: string;
  date: string;
  lead_time_days: number;
  incoterm: string;
  currency: string;
  total_amount: string;
  selected: boolean;
}
interface GoodsReceipt {
  id: string;
  number: string;
  po_number: string;
  warehouse_code: string;
  receipt_date: string;
  status: string;
}
interface PurchaseRequest {
  id: string;
  number: string;
  department_name: string | null;
  needed_by: string | null;
  justification: string;
  status: string;
}
interface SupplierRFQ {
  id: string;
  number: string;
  issue_date: string;
  closing_date: string | null;
  currency: string;
  incoterm: string;
  status: string;
}
interface RefItem { id: string; name: string; sku?: string; cost?: string; }

export default function PurchasingPage() {
  const [tab, setTab] = useState<"requests" | "rfqs" | "offers" | "orders" | "receipts">("orders");
  const [requests, setRequests] = useState<PurchaseRequest[]>([]);
  const [rfqs, setRfqs] = useState<SupplierRFQ[]>([]);
  const [orders, setOrders] = useState<PurchaseOrder[]>([]);
  const [offers, setOffers] = useState<SupplierOffer[]>([]);
  const [receipts, setReceipts] = useState<GoodsReceipt[]>([]);
  const [suppliers, setSuppliers] = useState<RefItem[]>([]);
  const [products, setProducts] = useState<RefItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [poOpen, setPoOpen] = useState(false);

  const [supplierId, setSupplierId] = useState("");
  const [date, setDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [currency, setCurrency] = useState("USD");
  const [incoterm, setIncoterm] = useState("FOB");
  const [lines, setLines] = useState([{ product: "", quantity: "1", unit_price: "0" }]);

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<PurchaseRequest>>("purchase-requests").catch(() => ({ results: [] } as unknown as PagedResponse<PurchaseRequest>)),
      api.get<PagedResponse<SupplierRFQ>>("rfqs").catch(() => ({ results: [] } as unknown as PagedResponse<SupplierRFQ>)),
      api.get<PagedResponse<PurchaseOrder>>("purchase-orders"),
      api.get<PagedResponse<SupplierOffer>>("supplier-offers"),
      api.get<PagedResponse<GoodsReceipt>>("receipts"),
      api.get<PagedResponse<RefItem>>("partners?partner_type=supplier"),
      api.get<PagedResponse<RefItem>>("products"),
    ])
      .then(([pr, rfq, po, of, grn, sup, prod]) => {
        setRequests(unwrapList(pr));
        setRfqs(unwrapList(rfq));
        setOrders(unwrapList(po));
        setOffers(unwrapList(of));
        setReceipts(unwrapList(grn));
        setSuppliers(unwrapList(sup));
        setProducts(unwrapList(prod));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const act = async (path: string, msg: string) => {
    try {
      await api.post(path);
      setSuccess(msg);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const createPo = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("purchase-orders", {
        supplier: supplierId,
        date,
        currency,
        incoterm,
        lines: lines.filter((l) => l.product),
      });
      setPoOpen(false);
      setLines([{ product: "", quantity: "1", unit_price: "0" }]);
      setSuccess("Purchase order created.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Import & Purchasing"
        subtitle="Supplier offers, purchase orders with approval limits, and goods receipts"
        actions={
          <button
            className="btn-primary"
            onClick={() => {
              setPoOpen(true);
              if (!supplierId && suppliers[0]) setSupplierId(suppliers[0].id);
            }}
          >
            <Plus className="h-4 w-4" /> New Purchase Order
          </button>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "requests", label: "Purchase Requests", count: requests.length },
          { key: "rfqs", label: "Supplier RFQs", count: rfqs.length },
          { key: "offers", label: "Supplier Offers", count: offers.length },
          { key: "orders", label: "Purchase Orders", count: orders.length },
          { key: "receipts", label: "Goods Receipts", count: receipts.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? (
        <LoadingState />
      ) : tab === "requests" ? (
        requests.length === 0 ? <EmptyState title="No purchase requests yet" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Department</th><th>Needed By</th><th>Justification</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {requests.map((pr) => (
                    <tr key={pr.id}>
                      <td className="font-mono text-xs font-semibold">{pr.number}</td>
                      <td>{pr.department_name || "—"}</td>
                      <td className="text-xs text-slate-500">{pr.needed_by || "—"}</td>
                      <td className="text-xs">{pr.justification || "—"}</td>
                      <td><StatusBadge status={pr.status} /></td>
                      <td className="space-x-2 text-right text-xs">
                        {pr.status === "draft" && <button className="font-medium text-brand-600 hover:underline" onClick={() => act(`purchase-requests/${pr.id}/submit`, "PR submitted.")}>Submit</button>}
                        {pr.status === "submitted" && <button className="font-medium text-emerald-600 hover:underline" onClick={() => act(`purchase-requests/${pr.id}/approve`, "PR approved.")}>Approve</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "rfqs" ? (
        rfqs.length === 0 ? <EmptyState title="No supplier RFQs yet" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Issue Date</th><th>Closing Date</th><th>Incoterm</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {rfqs.map((r) => (
                    <tr key={r.id}>
                      <td className="font-mono text-xs font-semibold">{r.number}</td>
                      <td className="text-xs">{r.issue_date}</td>
                      <td className="text-xs">{r.closing_date || "—"}</td>
                      <td>{r.incoterm}</td>
                      <td><StatusBadge status={r.status} /></td>
                      <td className="space-x-2 text-right text-xs">
                        {r.status === "draft" && <button className="font-medium text-brand-600 hover:underline" onClick={() => act(`rfqs/${r.id}/issue`, "RFQ issued.")}>Issue</button>}
                        {r.status === "issued" && <button className="font-medium text-slate-600 hover:underline" onClick={() => act(`rfqs/${r.id}/close`, "RFQ closed.")}>Close</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "orders" ? (
        orders.length === 0 ? (
          <EmptyState title="No purchase orders yet" action={<button className="btn-primary" onClick={() => setPoOpen(true)}><Plus className="h-4 w-4" /> Create PO</button>} />
        ) : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Supplier</th><th>Date</th><th>Incoterm</th><th className="text-right">Total</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {orders.map((po) => (
                    <tr key={po.id}>
                      <td className="font-mono text-xs font-semibold text-brand-700 dark:text-brand-300">{po.number}</td>
                      <td className="font-medium">{po.supplier_name_snapshot}</td>
                      <td className="text-xs text-slate-500">{po.date}</td>
                      <td><span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-medium dark:bg-slate-800">{po.incoterm}</span></td>
                      <td className="text-right font-semibold">{fmtMoney(po.grand_total, po.currency)}</td>
                      <td><StatusBadge status={po.status} /></td>
                      <td className="space-x-2 text-right text-xs">
                        {po.status === "draft" && <button className="font-medium text-brand-600 hover:underline" onClick={() => act(`purchase-orders/${po.id}/submit`, "PO submitted.")}>Submit</button>}
                        {po.status === "submitted" && <button className="font-medium text-emerald-600 hover:underline" onClick={() => act(`purchase-orders/${po.id}/approve`, "PO approved.")}>Approve</button>}
                        {(po.status === "approved" || po.status === "issued") && <button className="font-medium text-violet-600 hover:underline" onClick={() => act(`purchase-orders/${po.id}/revise`, "New PO revision created.")}>Revise</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "offers" ? (
        offers.length === 0 ? <EmptyState title="No supplier offers yet" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Ref</th><th>Supplier</th><th>Date</th><th>Lead Time</th><th>Incoterm</th><th className="text-right">Total</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {offers.map((o) => (
                    <tr key={o.id}>
                      <td className="font-mono text-xs font-semibold">{o.reference}</td>
                      <td className="font-medium">{o.supplier_name_snapshot}{o.selected ? " ★" : ""}</td>
                      <td className="text-xs text-slate-500">{o.date}</td>
                      <td>{o.lead_time_days}d</td>
                      <td>{o.incoterm}</td>
                      <td className="text-right font-semibold">{fmtMoney(o.total_amount, o.currency)}</td>
                      <td className="space-x-2 text-right text-xs">
                        {!o.selected && <button className="font-medium text-brand-600 hover:underline" onClick={() => act(`supplier-offers/${o.id}/select`, "Offer selected.")}>Select</button>}
                        <button className="font-medium text-emerald-600 hover:underline" onClick={() => act(`supplier-offers/${o.id}/convert-to-po`, "Converted to Purchase Order.")}>Convert → PO</button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : receipts.length === 0 ? <EmptyState title="No goods receipts yet" /> : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Number</th><th>PO</th><th>Warehouse</th><th>Date</th><th>Status</th><th className="text-right">Action</th></tr></thead>
              <tbody>
                {receipts.map((g) => (
                  <tr key={g.id}>
                    <td className="font-mono text-xs font-semibold">{g.number}</td>
                    <td>{g.po_number}</td>
                    <td>{g.warehouse_code}</td>
                    <td className="text-xs text-slate-500">{g.receipt_date}</td>
                    <td><StatusBadge status={g.status} /></td>
                    <td className="text-right">
                      {g.status === "draft" && (
                        <button className="text-xs font-medium text-emerald-600 hover:underline" onClick={() => act(`receipts/${g.id}/post`, "Goods receipt posted to stock ledger.")}>
                          Post to Stock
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

      <Modal open={poOpen} title="New Purchase Order" onClose={() => setPoOpen(false)} wide>
        <form onSubmit={createPo} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-4">
            <div className="sm:col-span-2">
              <label className="label">Supplier</label>
              <select className="input" required value={supplierId} onChange={(e) => setSupplierId(e.target.value)}>
                <option value="">Select supplier...</option>
                {suppliers.map((s) => <option key={s.id} value={s.id}>{s.name}</option>)}
              </select>
            </div>
            <div><label className="label">Date</label><input className="input" type="date" required value={date} onChange={(e) => setDate(e.target.value)} /></div>
            <div>
              <label className="label">Incoterm</label>
              <select className="input" value={incoterm} onChange={(e) => setIncoterm(e.target.value)}>
                {["EXW", "FCA", "FOB", "CFR", "CIF", "DAP", "DDP"].map((i) => <option key={i} value={i}>{i}</option>)}
              </select>
            </div>
          </div>
          <div>
            <label className="label">Currency</label>
            <input className="input w-32" maxLength={3} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} />
          </div>
          <div>
            <div className="mb-2 flex items-center justify-between">
              <label className="label mb-0">Order Lines</label>
              <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setLines([...lines, { product: "", quantity: "1", unit_price: "0" }])}>+ Add line</button>
            </div>
            <div className="space-y-2">
              {lines.map((line, idx) => (
                <div key={idx} className="grid grid-cols-12 items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/50 p-2 dark:border-slate-800 dark:bg-slate-800/30">
                  <select
                    className="input col-span-6"
                    required
                    value={line.product}
                    onChange={(e) => {
                      const prod = products.find((p) => p.id === e.target.value);
                      const next = [...lines];
                      next[idx] = { ...line, product: e.target.value, unit_price: prod?.cost || line.unit_price };
                      setLines(next);
                    }}
                  >
                    <option value="">Select product...</option>
                    {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
                  </select>
                  <input className="input col-span-2" type="number" step="0.0001" value={line.quantity} onChange={(e) => { const n = [...lines]; n[idx] = { ...line, quantity: e.target.value }; setLines(n); }} />
                  <input className="input col-span-3" type="number" step="0.01" value={line.unit_price} onChange={(e) => { const n = [...lines]; n[idx] = { ...line, unit_price: e.target.value }; setLines(n); }} />
                  <button type="button" className="col-span-1 flex justify-center text-slate-400 hover:text-rose-600" onClick={() => setLines(lines.filter((_, i) => i !== idx))}><Trash2 className="h-4 w-4" /></button>
                </div>
              ))}
            </div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setPoOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Purchase Order</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
