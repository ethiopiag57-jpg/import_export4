"use client";
import React, { useEffect, useState } from "react";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface Tender {
  id: string;
  reference: string;
  title: string;
  issuer: string;
  closing_at: string;
  status: string;
  go_no_go: string;
  estimated_value: string;
  currency: string;
  bid_security_amount: string;
  bid_security_expiry: string | null;
}

export default function TendersPage() {
  const [items, setItems] = useState<Tender[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ reference: "", title: "", issuer: "", closing_at: "", estimated_value: "0", currency: "USD", bid_security_amount: "0" });

  const load = () => {
    setLoading(true);
    api.get<PagedResponse<Tender>>("tenders").then((d) => setItems(unwrapList(d))).catch((e: ApiError) => setError(e.message)).finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("tenders", form);
      setOpen(false);
      setSuccess("Tender registered.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const decide = async (id: string, dec: "go" | "no_go") => {
    const reason = window.prompt(`Reason for ${dec.toUpperCase()}:`);
    if (!reason) return;
    try {
      await api.post(`tenders/${id}/decision`, { go_no_go: dec, reason });
      setSuccess("Decision saved.");
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Tenders & Bids"
        subtitle="Go / No-Go decisions, checklists, bid security tracking, and sales order conversion"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Register Tender</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : items.length === 0 ? <EmptyState title="No tenders registered" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Ref</th><th>Title</th><th>Issuer</th><th>Closing</th><th>Est. Value</th><th>Go/No-Go</th><th>Status</th><th>Action</th></tr></thead>
            <tbody>
              {items.map((t) => (
                <tr key={t.id}>
                  <td className="font-mono text-xs font-semibold">{t.reference}</td>
                  <td className="font-medium">{t.title}</td>
                  <td>{t.issuer}</td>
                  <td className="text-xs">{new Date(t.closing_at).toLocaleString()}</td>
                  <td>{fmtMoney(t.estimated_value, t.currency)}</td>
                  <td><StatusBadge status={t.go_no_go} /></td>
                  <td><StatusBadge status={t.status} /></td>
                  <td className="space-x-2 text-xs">
                    {t.go_no_go === "pending" && (
                      <>
                        <button className="text-emerald-600 hover:underline" onClick={() => decide(t.id, "go")}>Go</button>
                        <button className="text-red-600 hover:underline" onClick={() => decide(t.id, "no_go")}>No-Go</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="Register Tender" onClose={() => setOpen(false)}>
        <form onSubmit={create} className="space-y-3">
          <div><label className="label">Reference</label><input className="input" required value={form.reference} onChange={(e) => setForm({ ...form, reference: e.target.value })} /></div>
          <div><label className="label">Title</label><input className="input" required value={form.title} onChange={(e) => setForm({ ...form, title: e.target.value })} /></div>
          <div><label className="label">Issuer</label><input className="input" required value={form.issuer} onChange={(e) => setForm({ ...form, issuer: e.target.value })} /></div>
          <div><label className="label">Closing Date/Time</label><input className="input" type="datetime-local" required value={form.closing_at} onChange={(e) => setForm({ ...form, closing_at: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Estimated Value</label><input className="input" type="number" step="0.01" value={form.estimated_value} onChange={(e) => setForm({ ...form, estimated_value: e.target.value })} /></div>
            <div><label className="label">Bid Security</label><input className="input" type="number" step="0.01" value={form.bid_security_amount} onChange={(e) => setForm({ ...form, bid_security_amount: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Register</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
