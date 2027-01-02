"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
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
  status?: string;
  version: number;
}

export default function CompanyProfilePage() {
  const [profile, setProfile] = useState<CompanyProfile | null>(null);
  const [form, setForm] = useState<CompanyProfile | null>(null);
  const [editOpen, setEditOpen] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get<CompanyProfile>("company")
      .then((d) => {
        setProfile(d);
        setForm(d);
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const openEdit = () => {
    if (!profile) return;
    setForm({ ...profile });
    setEditOpen(true);
  };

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
      setProfile(updated);
      setForm(updated);
      setEditOpen(false);
      setSuccess("Company profile updated.");
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const countryLabel = (code: string) => {
    const found = TRADE_COUNTRIES.find((c) => c.code === code);
    return found ? `${found.code} — ${found.name}` : code || "—";
  };
  const currencyLabel = (code: string) => {
    const found = TRADE_CURRENCIES.find((c) => c.code === code);
    return found ? `${found.code} — ${found.name}` : code || "—";
  };
  const businessLabel = (val: string) => {
    const found = BUSINESS_TYPES.find((b) => b.value === val);
    return found ? found.label : val || "—";
  };
  const fiscalLabel = (m: number) => {
    const found = FISCAL_MONTHS.find((x) => x.value === m);
    return found ? found.label : String(m || 1);
  };

  const rows: { section: string; label: string; value: React.ReactNode }[] = profile
    ? [
        { section: "Legal Identity", label: "Legal Name", value: <span className="font-semibold">{profile.name}</span> },
        { section: "Legal Identity", label: "Business Type", value: businessLabel(profile.business_type) },
        { section: "Legal Identity", label: "Status", value: <StatusBadge status={profile.status || "active"} /> },
        { section: "Legal Identity", label: "Registration No.", value: <span className="font-mono">{profile.registration_no || "—"}</span> },
        { section: "Legal Identity", label: "TIN / Tax ID", value: <span className="font-mono">{profile.tin || "—"}</span> },
        { section: "Legal Identity", label: "Trade Licence No.", value: <span className="font-mono">{profile.trade_licence_no || "—"}</span> },
        { section: "Legal Identity", label: "Trade Licence Expiry", value: <span className="font-mono">{profile.trade_licence_expiry || "—"}</span> },
        { section: "Legal Identity", label: "BIN (Optional)", value: <span className="font-mono">{profile.bin || "—"}</span> },
        { section: "Legal Identity", label: "ERC / IRC No.", value: <span className="font-mono">{profile.erc_no || profile.irc_no || "—"}</span> },
        { section: "Location & Contact", label: "Country", value: countryLabel(profile.country) },
        { section: "Location & Contact", label: "Official Email", value: profile.email || "—" },
        { section: "Location & Contact", label: "Phone", value: profile.phone || "—" },
        { section: "Location & Contact", label: "Address", value: profile.address || "—" },
        { section: "Financial & Approvals", label: "Base Currency", value: currencyLabel(profile.base_currency) },
        { section: "Financial & Approvals", label: "Fiscal Year Start", value: fiscalLabel(profile.fiscal_year_start_month) },
        { section: "Financial & Approvals", label: "NBE / Bank Account No.", value: <span className="font-mono">{profile.nbe_account_no || "—"}</span> },
        { section: "Financial & Approvals", label: "PO Approval Limit", value: <span className="font-mono">{profile.po_approval_limit || "0.00"}</span> },
        { section: "Financial & Approvals", label: "Misc Cost Approval Limit", value: <span className="font-mono">{profile.misc_cost_approval_limit || "0.00"}</span> },
        { section: "Financial & Approvals", label: "Authorized Signatory", value: profile.signature_name || "—" },
      ]
    : [];

  return (
    <AppShell>
      <PageHeader
        title="Company Profile"
        subtitle="Legal identity, registration numbers, trade licences, approvals, and contact details"
        badge={profile ? `v${profile.version}` : undefined}
        actions={profile ? <button className="btn-primary" onClick={openEdit}>Edit Profile</button> : undefined}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : profile ? (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Section</th>
                <th>Attribute</th>
                <th>Value</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((r) => (
                <tr key={`${r.section}-${r.label}`}>
                  <td className="text-xs font-semibold uppercase tracking-wider text-slate-400">{r.section}</td>
                  <td className="font-medium text-slate-700 dark:text-slate-200">{r.label}</td>
                  <td className="text-sm text-slate-900 dark:text-white">{r.value}</td>
                  <td className="text-right">
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={openEdit}>Edit</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : null}

      <Modal open={editOpen} title="Edit Company Profile" onClose={() => setEditOpen(false)} wide>
        {form && (
          <form onSubmit={save} autoComplete="off" className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Legal Identity &amp; Licences</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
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
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Location &amp; Contact</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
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
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Financial &amp; Approval Defaults</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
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

            <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
              <button type="button" className="btn-secondary" onClick={() => setEditOpen(false)}>Cancel</button>
              <button type="submit" className="btn-primary">Save Company Profile</button>
            </div>
          </form>
        )}
      </Modal>
    </AppShell>
  );
}
