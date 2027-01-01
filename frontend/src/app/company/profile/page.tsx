"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { BUSINESS_TYPES, FISCAL_MONTHS, TRADE_COUNTRIES, TRADE_CURRENCIES } from "@/lib/companyOptions";

interface CompanyProfile {
  name: string;
  registration_no: string;
  business_type: string;
  country: string;
  base_currency: string;
  fiscal_year_start_month: number;
  email: string;
  phone: string;
  address: string;
  tin: string;
  trade_licence_no: string;
  trade_licence_expiry: string | null;
  bin: string;
  erc_no: string;
  irc_no: string;
  nbe_account_no: string;
  po_approval_limit: string;
  misc_cost_approval_limit: string;
  signature_name: string;
  version: number;
}

export default function CompanyProfilePage() {
  const [form, setForm] = useState<CompanyProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get<CompanyProfile>("company")
      .then(setForm)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    setError("");
    setSuccess("");
    try {
      const updated = await api.patch<CompanyProfile>("company", {
        ...form,
        trade_licence_expiry: form.trade_licence_expiry || null,
      });
      setForm(updated);
      setSuccess("Company profile updated.");
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader title="Company Profile" subtitle="Legal identity, registration numbers, trade licences, approvals, and contact details" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />
      {loading ? <LoadingState /> : form ? (
        <form onSubmit={save} className="card max-w-4xl space-y-6 p-6">
          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Legal Identity &amp; Licences</p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
              <div><label className="label">Legal Name *</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
              <div>
                <label className="label">Business Type</label>
                <select className="input" value={form.business_type || "import_export"} onChange={(e) => setForm({ ...form, business_type: e.target.value })}>
                  {BUSINESS_TYPES.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
                </select>
              </div>
              <div><label className="label">Registration No.</label><input className="input font-mono" value={form.registration_no || ""} onChange={(e) => setForm({ ...form, registration_no: e.target.value })} /></div>
              <div><label className="label">TIN / Tax ID</label><input className="input font-mono" value={form.tin || ""} onChange={(e) => setForm({ ...form, tin: e.target.value })} /></div>
              <div><label className="label">Trade Licence No.</label><input className="input font-mono" value={form.trade_licence_no || ""} onChange={(e) => setForm({ ...form, trade_licence_no: e.target.value })} /></div>
              <div><label className="label">Trade Licence Expiry</label><input className="input" type="date" value={form.trade_licence_expiry || ""} onChange={(e) => setForm({ ...form, trade_licence_expiry: e.target.value })} /></div>
              <div><label className="label">BIN (Optional)</label><input className="input font-mono" value={form.bin || ""} onChange={(e) => setForm({ ...form, bin: e.target.value })} /></div>
              <div><label className="label">ERC / IRC No.</label><input className="input font-mono" value={form.erc_no || ""} onChange={(e) => setForm({ ...form, erc_no: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Location &amp; Contact</p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="label">Country</label>
                <select className="input" value={form.country || "ET"} onChange={(e) => setForm({ ...form, country: e.target.value })}>
                  {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div><label className="label">Official Email</label><input className="input" type="email" value={form.email || ""} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
              <div><label className="label">Phone</label><input className="input" value={form.phone || ""} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
              <div className="sm:col-span-3"><label className="label">Address</label><textarea className="input" rows={2} value={form.address || ""} onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-3 text-xs font-semibold uppercase tracking-wider text-slate-400">Financial &amp; Approval Defaults</p>
            <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
              <div>
                <label className="label">Base Currency</label>
                <select className="input" value={form.base_currency || "ETB"} onChange={(e) => setForm({ ...form, base_currency: e.target.value })}>
                  {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Fiscal Start Month</label>
                <select className="input" value={form.fiscal_year_start_month || 1} onChange={(e) => setForm({ ...form, fiscal_year_start_month: Number(e.target.value) })}>
                  {FISCAL_MONTHS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
              </div>
              <div><label className="label">NBE / Bank Account No.</label><input className="input font-mono" value={form.nbe_account_no || ""} onChange={(e) => setForm({ ...form, nbe_account_no: e.target.value })} /></div>
              <div><label className="label">PO Approval Limit</label><input className="input" type="number" step="0.01" value={form.po_approval_limit || "0"} onChange={(e) => setForm({ ...form, po_approval_limit: e.target.value })} /></div>
              <div><label className="label">Misc Cost Approval Limit</label><input className="input" type="number" step="0.01" value={form.misc_cost_approval_limit || "0"} onChange={(e) => setForm({ ...form, misc_cost_approval_limit: e.target.value })} /></div>
              <div><label className="label">Authorized Signatory</label><input className="input" value={form.signature_name || ""} onChange={(e) => setForm({ ...form, signature_name: e.target.value })} /></div>
            </div>
          </div>

          <div className="flex justify-end border-t border-slate-200 pt-4 dark:border-slate-800">
            <button type="submit" className="btn-primary">Save Company Profile</button>
          </div>
        </form>
      ) : null}
    </AppShell>
  );
}
