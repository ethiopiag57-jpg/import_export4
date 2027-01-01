"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface ExportDash {
  buyer_inquiries: number;
  pending_quotations: number;
  approved_quotations: number;
  confirmed_export_orders: number;
  orders_awaiting_packing: number;
  orders_ready_for_shipment: number;
  active_shipments: number;
  delivered_shipments: number;
  expected_export_proceeds: string;
  received_export_payments: string;
  outstanding_export_payments: string;
}
interface InquiryRow {
  id: string;
  number: string;
  buyer_name: string;
  country: string;
  product_sku: string;
  product_name: string;
  quantity: string;
  target_price: string;
  currency: string;
  status: string;
  quotation_number: string | null;
}
interface Option { id: string; name: string; sku?: string; selling_price?: string; }

export default function ExportsPage() {
  const [dash, setDash] = useState<ExportDash | null>(null);
  const [inquiries, setInquiries] = useState<InquiryRow[]>([]);
  const [buyers, setBuyers] = useState<Option[]>([]);
  const [products, setProducts] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);

  const [buyer, setBuyer] = useState("");
  const [product, setProduct] = useState("");
  const [qty, setQty] = useState("100");
  const [targetPrice, setTargetPrice] = useState("0");
  const [currency, setCurrency] = useState("USD");
  const [destination, setDestination] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<ExportDash>("exports/dashboard"),
      api.get<PagedResponse<InquiryRow>>("buyer-inquiries"),
      api.get<PagedResponse<Option>>("partners?partner_type=buyer").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
      api.get<PagedResponse<Option>>("products").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
    ])
      .then(([d, inq, buy, prod]) => {
        setDash(d);
        setInquiries(unwrapList(inq));
        setBuyers(unwrapList(buy));
        setProducts(unwrapList(prod));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const createInquiry = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("buyer-inquiries", {
        buyer,
        product,
        quantity: qty,
        target_price: targetPrice,
        currency,
        delivery_destination: destination,
      });
      setOpen(false);
      setSuccess("Buyer inquiry registered.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const convert = async (id: string) => {
    setError("");
    try {
      const res = await api.post<{ quotation_number: string }>(`buyer-inquiries/${id}/convert-to-quotation`);
      setSuccess(`Converted to Quotation ${res.quotation_number}.`);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Export Management"
        subtitle="Buyer inquiries, quotations, export order fulfilment, shipments, and export proceeds"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>New Buyer Inquiry</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {dash && (
        <div className="mb-6 grid grid-cols-2 gap-4 lg:grid-cols-5">
          <div className="card p-4"><p className="text-xs text-slate-500">Inquiries / Quotes</p><p className="mt-1 text-2xl font-bold">{dash.buyer_inquiries}</p><p className="text-[11px] text-amber-600">{dash.pending_quotations} pending quotes</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Export Orders</p><p className="mt-1 text-2xl font-bold">{dash.confirmed_export_orders}</p><p className="text-[11px] text-slate-400">{dash.orders_awaiting_packing} awaiting packing</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Shipments</p><p className="mt-1 text-2xl font-bold">{dash.active_shipments}</p><p className="text-[11px] text-emerald-600">{dash.delivered_shipments} delivered</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Expected Proceeds</p><p className="mt-1 text-lg font-bold">{fmtMoney(dash.expected_export_proceeds)}</p><p className="text-[11px] text-emerald-600">{fmtMoney(dash.received_export_payments)} received</p></div>
          <div className="card p-4"><p className="text-xs text-slate-500">Outstanding</p><p className="mt-1 text-lg font-bold text-rose-600">{fmtMoney(dash.outstanding_export_payments)}</p></div>
        </div>
      )}

      {loading ? <LoadingState /> : inquiries.length === 0 ? (
        <EmptyState title="No buyer inquiries yet" description="Register buyer inquiries and convert them straight into quotations." />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Number</th><th>Buyer</th><th>Product</th><th>Qty</th><th className="text-right">Target Price</th><th>Quotation</th><th>Status</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {inquiries.map((i) => (
                <tr key={i.id}>
                  <td className="font-mono text-xs font-semibold">{i.number}</td>
                  <td><div className="font-medium">{i.buyer_name}</div><div className="text-xs text-slate-400">{i.country}</div></td>
                  <td className="text-xs">{i.product_sku} — {i.product_name}</td>
                  <td>{i.quantity}</td>
                  <td className="text-right font-semibold">{fmtMoney(i.target_price, i.currency)}</td>
                  <td className="font-mono text-xs">{i.quotation_number || "—"}</td>
                  <td><StatusBadge status={i.status === "new" ? "open" : i.status} /></td>
                  <td className="text-right">
                    {!i.quotation_number && (
                      <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => convert(i.id)}>Convert → Quotation</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="New Buyer Inquiry" onClose={() => setOpen(false)}>
        <form onSubmit={createInquiry} className="space-y-4">
          <div>
            <label className="label">Buyer</label>
            <select className="input" required value={buyer} onChange={(e) => setBuyer(e.target.value)}>
              <option value="">Select buyer...</option>
              {buyers.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Product</label>
            <select className="input" required value={product} onChange={(e) => {
              setProduct(e.target.value);
              const found = products.find((p) => p.id === e.target.value);
              if (found?.selling_price) setTargetPrice(found.selling_price);
            }}>
              <option value="">Select product...</option>
              {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
            </select>
          </div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Quantity</label><input className="input" type="number" step="0.0001" required value={qty} onChange={(e) => setQty(e.target.value)} /></div>
            <div><label className="label">Target Price</label><input className="input" type="number" step="0.01" required value={targetPrice} onChange={(e) => setTargetPrice(e.target.value)} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></div>
          </div>
          <div><label className="label">Delivery Destination</label><input className="input" value={destination} onChange={(e) => setDestination(e.target.value)} placeholder="Hamburg Port, DE" /></div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Inquiry</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
