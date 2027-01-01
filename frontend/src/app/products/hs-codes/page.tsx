"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface HSCodeRow {
  id: string;
  code: string;
  description: string;
  chapter: string;
  heading: string;
  country_code: string;
  permit_requirements: string;
  ai_suggested: boolean;
  verified: boolean;
  verified_by_email: string | null;
}

export default function HSCodesPage() {
  const [rows, setRows] = useState<HSCodeRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: "", country_code: "ET", description: "", tariff_notes: "", permit_requirements: "" });

  const load = () => {
    setLoading(true);
    api
      .get<PagedResponse<HSCodeRow>>("hs-codes")
      .then((d) => setRows(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("hs-codes", form);
      setSuccess("HS code added.");
      setOpen(false);
      setForm({ code: "", country_code: "ET", description: "", tariff_notes: "", permit_requirements: "" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const verify = async (id: string) => {
    setError("");
    try {
      await api.post(`hs-codes/${id}/verify`);
      setSuccess("HS code verified for official use.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="HS Code Management"
        subtitle="Tariff classification notes, permits, and human verification before customs use"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>Add HS Code</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : rows.length === 0 ? (
        <EmptyState title="No HS codes recorded yet" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>HS Code</th><th>Country</th><th>Chapter / Heading</th><th>Description</th><th>Permits</th><th>Status</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {rows.map((h) => (
                <tr key={h.id}>
                  <td className="font-mono text-xs font-semibold">{h.code}{h.ai_suggested ? " (AI)" : ""}</td>
                  <td>{h.country_code}</td>
                  <td className="font-mono text-xs">{h.chapter} / {h.heading}</td>
                  <td className="text-xs">{h.description}</td>
                  <td className="text-xs text-slate-500">{h.permit_requirements || "—"}</td>
                  <td><StatusBadge status={h.verified ? "approved" : "pending"} /></td>
                  <td className="text-right">
                    {!h.verified && <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => verify(h.id)}>Verify</button>}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="Add HS Code" onClose={() => setOpen(false)}>
        <form onSubmit={create} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div><label className="label">HS Code</label><input className="input font-mono" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="090111" /></div>
            <div><label className="label">Country (ISO-2)</label><input className="input" maxLength={2} value={form.country_code} onChange={(e) => setForm({ ...form, country_code: e.target.value.toUpperCase() })} /></div>
          </div>
          <div><label className="label">Description</label><textarea className="input" rows={2} required value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div><label className="label">Tariff Notes</label><textarea className="input" rows={2} value={form.tariff_notes} onChange={(e) => setForm({ ...form, tariff_notes: e.target.value })} /></div>
          <div><label className="label">Permit Requirements</label><input className="input" value={form.permit_requirements} onChange={(e) => setForm({ ...form, permit_requirements: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save HS Code</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
