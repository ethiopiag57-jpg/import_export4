"use client";
import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface LC {
  id: string;
  number: string;
  direction: string;
  partner_name: string | null;
  amount: string;
  currency: string;
  latest_ship_date: string | null;
  expiry_date: string;
  days_to_expiry: number;
  status: string;
}
interface Payment {
  id: string;
  number: string;
  direction: string;
  partner_name: string;
  amount: string;
  currency: string;
  exchange_rate: string;
  payment_date: string;
  status: string;
  realised_fx_gain_loss: string;
  fx_retained_amount: string;
  fx_surrendered_amount: string;
}
interface Ageing {
  summary: Record<string, string>;
  invoices: { invoice_id: string; number: string; buyer: string; currency: string; balance: string; days_overdue: number; bucket: string }[];
}
interface PartnerRef { id: string; name: string; partner_type: string; }

export default function FinancePage() {
  const [tab, setTab] = useState<"lcs" | "payments" | "ageing">("lcs");
  const [lcs, setLcs] = useState<LC[]>([]);
  const [payments, setPayments] = useState<Payment[]>([]);
  const [ageing, setAgeing] = useState<Ageing | null>(null);
  const [partners, setPartners] = useState<PartnerRef[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [lcOpen, setLcOpen] = useState(false);
  const [lcForm, setLcForm] = useState({ number: "", direction: "export", partner: "", amount: "10000", currency: "USD", latest_ship_date: "", expiry_date: "" });

  const [payOpen, setPayOpen] = useState(false);
  const [payForm, setPayForm] = useState({ direction: "inbound", partner: "", amount: "1000", currency: "USD", exchange_rate: "150", payment_date: new Date().toISOString().slice(0, 10), export_type: "goods", reference: "" });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<LC>>("lcs"),
      api.get<PagedResponse<Payment>>("payments"),
      api.get<Ageing>("payments/ageing"),
      api.get<PagedResponse<PartnerRef>>("partners"),
    ])
      .then(([l, p, a, pt]) => {
        setLcs(unwrapList(l));
        setPayments(unwrapList(p));
        setAgeing(a);
        setPartners(unwrapList(pt));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const approvePayment = async (id: string) => {
    try {
      await api.post(`payments/${id}/approve`);
      setSuccess("Payment approved.");
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const createLc = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("lcs", { ...lcForm, partner: lcForm.partner || null, latest_ship_date: lcForm.latest_ship_date || null });
      setLcOpen(false);
      setSuccess("Letter of credit recorded.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const createPayment = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("payments", payForm);
      setPayOpen(false);
      setSuccess("Payment recorded (awaiting maker-checker approval).");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Finance, LC & Payments"
        subtitle="Letters of credit, FX surrender/retention, maker-checker payments, and receivables ageing"
        actions={
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={() => { setLcOpen(true); if (!lcForm.partner && partners[0]) setLcForm((f) => ({ ...f, partner: partners[0].id })); }}>
              <Plus className="h-4 w-4" /> New LC
            </button>
            <button className="btn-primary" onClick={() => { setPayOpen(true); if (!payForm.partner && partners[0]) setPayForm((f) => ({ ...f, partner: partners[0].id })); }}>
              <Plus className="h-4 w-4" /> Record Payment
            </button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "lcs", label: "Letters of Credit", count: lcs.length },
          { key: "payments", label: "Payments", count: payments.length },
          { key: "ageing", label: "Receivables Ageing", count: ageing?.invoices.length || 0 },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? (
        <LoadingState />
      ) : tab === "lcs" ? (
        lcs.length === 0 ? <EmptyState title="No letters of credit recorded" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Direction</th><th>Partner</th><th className="text-right">Amount</th><th>Latest Ship</th><th>Expiry</th><th>Status</th></tr></thead>
                <tbody>
                  {lcs.map((lc) => (
                    <tr key={lc.id}>
                      <td className="font-mono text-xs font-semibold text-brand-700 dark:text-brand-300">{lc.number}</td>
                      <td className="capitalize">{lc.direction}</td>
                      <td className="font-medium">{lc.partner_name || "—"}</td>
                      <td className="text-right font-semibold">{fmtMoney(lc.amount, lc.currency)}</td>
                      <td className="text-xs text-slate-500">{lc.latest_ship_date || "—"}</td>
                      <td className="text-xs">{lc.expiry_date} <span className="text-slate-400">({lc.days_to_expiry}d)</span></td>
                      <td><StatusBadge status={lc.status} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "payments" ? (
        payments.length === 0 ? <EmptyState title="No payments recorded" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Partner</th><th className="text-right">Amount</th><th>Rate</th><th className="text-right">FX Gain/Loss</th><th>Retained / Surrendered</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {payments.map((p) => (
                    <tr key={p.id}>
                      <td className="font-mono text-xs font-semibold">{p.number}</td>
                      <td className="font-medium">{p.partner_name}</td>
                      <td className="text-right font-semibold">{fmtMoney(p.amount, p.currency)}</td>
                      <td className="text-xs">{p.exchange_rate}</td>
                      <td className="text-right text-xs">{fmtMoney(p.realised_fx_gain_loss)}</td>
                      <td className="text-xs">{fmtMoney(p.fx_retained_amount)} / {fmtMoney(p.fx_surrendered_amount)}</td>
                      <td><StatusBadge status={p.status} /></td>
                      <td className="text-right">
                        {p.status === "draft" && (
                          <button className="text-xs font-semibold text-emerald-600 hover:underline" onClick={() => approvePayment(p.id)}>Approve</button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : (
        <div className="space-y-4">
          {ageing && (
            <div className="grid grid-cols-2 gap-3 sm:grid-cols-5">
              {Object.entries(ageing.summary).map(([k, v]) => (
                <div key={k} className="card p-4">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-slate-400">{k.replace(/_/g, " ")}</p>
                  <p className="mt-1 text-lg font-bold tabular-nums">{fmtMoney(v)}</p>
                </div>
              ))}
            </div>
          )}
          {!ageing || ageing.invoices.length === 0 ? (
            <EmptyState title="No outstanding receivables" />
          ) : (
            <div className="card overflow-hidden">
              <div className="table-wrap">
                <table className="data-table">
                  <thead><tr><th>Invoice</th><th>Buyer</th><th className="text-right">Balance</th><th>Days Overdue</th><th>Bucket</th></tr></thead>
                  <tbody>
                    {ageing.invoices.map((r) => (
                      <tr key={r.invoice_id}>
                        <td className="font-mono text-xs font-semibold">{r.number}</td>
                        <td className="font-medium">{r.buyer}</td>
                        <td className="text-right font-semibold">{fmtMoney(r.balance, r.currency)}</td>
                        <td>{r.days_overdue}</td>
                        <td><StatusBadge status={r.bucket} /></td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </div>
          )}
        </div>
      )}

      <Modal open={lcOpen} title="New Letter of Credit" onClose={() => setLcOpen(false)}>
        <form onSubmit={createLc} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">LC Number</label><input className="input" required value={lcForm.number} onChange={(e) => setLcForm({ ...lcForm, number: e.target.value })} /></div>
            <div><label className="label">Direction</label><select className="input" value={lcForm.direction} onChange={(e) => setLcForm({ ...lcForm, direction: e.target.value })}><option value="export">Export LC</option><option value="import">Import LC</option></select></div>
          </div>
          <div><label className="label">Partner</label><select className="input" value={lcForm.partner} onChange={(e) => setLcForm({ ...lcForm, partner: e.target.value })}><option value="">Select partner...</option>{partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Amount</label><input className="input" type="number" step="0.01" required value={lcForm.amount} onChange={(e) => setLcForm({ ...lcForm, amount: e.target.value })} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={lcForm.currency} onChange={(e) => setLcForm({ ...lcForm, currency: e.target.value.toUpperCase() })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Latest Shipment</label><input className="input" type="date" value={lcForm.latest_ship_date} onChange={(e) => setLcForm({ ...lcForm, latest_ship_date: e.target.value })} /></div>
            <div><label className="label">Expiry Date</label><input className="input" type="date" required value={lcForm.expiry_date} onChange={(e) => setLcForm({ ...lcForm, expiry_date: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2"><button type="button" className="btn-secondary" onClick={() => setLcOpen(false)}>Cancel</button><button type="submit" className="btn-primary">Save LC</button></div>
        </form>
      </Modal>

      <Modal open={payOpen} title="Record Payment" subtitle="A different authorized user must approve (maker-checker)." onClose={() => setPayOpen(false)}>
        <form onSubmit={createPayment} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Direction</label><select className="input" value={payForm.direction} onChange={(e) => setPayForm({ ...payForm, direction: e.target.value })}><option value="inbound">Inbound Receipt</option><option value="outbound">Outbound Payment</option></select></div>
            <div><label className="label">Export Type</label><select className="input" value={payForm.export_type} onChange={(e) => setPayForm({ ...payForm, export_type: e.target.value })}><option value="goods">Goods</option><option value="service">Service</option></select></div>
          </div>
          <div><label className="label">Partner</label><select className="input" required value={payForm.partner} onChange={(e) => setPayForm({ ...payForm, partner: e.target.value })}><option value="">Select partner...</option>{partners.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}</select></div>
          <div className="grid grid-cols-3 gap-3">
            <div><label className="label">Amount</label><input className="input" type="number" step="0.01" required value={payForm.amount} onChange={(e) => setPayForm({ ...payForm, amount: e.target.value })} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={payForm.currency} onChange={(e) => setPayForm({ ...payForm, currency: e.target.value.toUpperCase() })} /></div>
            <div><label className="label">FX Rate</label><input className="input" type="number" step="0.000001" value={payForm.exchange_rate} onChange={(e) => setPayForm({ ...payForm, exchange_rate: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Date</label><input className="input" type="date" required value={payForm.payment_date} onChange={(e) => setPayForm({ ...payForm, payment_date: e.target.value })} /></div>
            <div><label className="label">Reference</label><input className="input" value={payForm.reference} onChange={(e) => setPayForm({ ...payForm, reference: e.target.value })} placeholder="TT / SWIFT ref" /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2"><button type="button" className="btn-secondary" onClick={() => setPayOpen(false)}>Cancel</button><button type="submit" className="btn-primary">Save Payment</button></div>
        </form>
      </Modal>
    </AppShell>
  );
}
