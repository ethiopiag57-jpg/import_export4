"use client";
import React, { useEffect, useState } from "react";
import { Building2, Globe2, Landmark, Pencil, ShieldCheck } from "lucide-react";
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
  supported_currencies?: string[];
  fiscal_year_start_month: number;
  email: string;
  phone: string;
  address: string;
  tin: string;
  trade_licence_no: string;
  trade_licence_expiry: string | null;
  bin: string;
  erc_no: string;
  erc_date?: string | null;
  irc_no: string;
  irc_date?: string | null;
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
        erc_date: form.erc_date || null,
        irc_date: form.irc_date || null,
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

  const DetailRow = ({ label, value, mono = false }: { label: string; value?: string | null; mono?: boolean }) => (
    <div className="flex items-start justify-between gap-4 border-b border-slate-100 py-2.5 last:border-0 dark:border-slate-800/80">
      <dt className="text-xs font-medium text-slate-500">{label}</dt>
      <dd className={`text-right text-sm font-medium text-slate-900 dark:text-white ${mono ? "font-mono text-xs" : ""}`}>
        {value || "—"}
      </dd>
    </div>
  );

  return (
    <AppShell>
      <PageHeader
        title="Company Profile"
        subtitle="Legal identity, trade licences, contact information, and financial defaults"
        badge={profile ? `v${profile.version}` : undefined}
        actions={
          profile ? (
            <button className="btn-primary" onClick={openEdit}>
              <Pencil className="h-4 w-4" /> Edit Profile
            </button>
          ) : undefined
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : profile ? (
        <div className="space-y-6">
          {/* Compact Identity Header Card */}
          <div className="card flex flex-col gap-4 p-6 sm:flex-row sm:items-center sm:justify-between">
            <div className="flex items-center gap-4">
              <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-2xl bg-gradient-to-br from-brand-600 to-indigo-600 text-white shadow-sm">
                <Building2 className="h-7 w-7" />
              </div>
              <div>
                <div className="flex flex-wrap items-center gap-2.5">
                  <h2 className="text-xl font-bold text-slate-900 dark:text-white">{profile.name}</h2>
                  <StatusBadge status={profile.status || "active"} />
                </div>
                <p className="mt-1 text-xs text-slate-500">
                  {businessLabel(profile.business_type)} · {countryLabel(profile.country)} · {profile.base_currency}
                </p>
              </div>
            </div>
            <div className="flex flex-wrap gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 px-3.5 py-2 dark:bg-slate-800/60">
                <p className="text-[10px] font-semibold uppercase text-slate-400">TIN</p>
                <p className="font-mono font-semibold text-slate-800 dark:text-slate-100">{profile.tin || "—"}</p>
              </div>
              <div className="rounded-xl bg-slate-50 px-3.5 py-2 dark:bg-slate-800/60">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Trade Licence</p>
                <p className="font-mono font-semibold text-slate-800 dark:text-slate-100">{profile.trade_licence_no || "—"}</p>
              </div>
            </div>
          </div>

          {/* 3-Column Modern Detail Cards */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="card p-5">
              <div className="mb-3 flex items-center gap-2">
                <ShieldCheck className="h-4 w-4 text-brand-600" />
                <h3 className="text-sm font-semibold">Legal Identity &amp; Licences</h3>
              </div>
              <dl>
                <DetailRow label="Legal Name" value={profile.name} />
                <DetailRow label="Business Type" value={businessLabel(profile.business_type)} />
                <DetailRow label="Registration No." value={profile.registration_no} mono />
                <DetailRow label="TIN / Tax ID" value={profile.tin} mono />
                <DetailRow label="Trade Licence No." value={profile.trade_licence_no} mono />
                <DetailRow label="Licence Expiry" value={profile.trade_licence_expiry} mono />
                <DetailRow label="BIN (Optional)" value={profile.bin} mono />
                <DetailRow label="ERC / IRC No." value={profile.erc_no || profile.irc_no} mono />
              </dl>
            </div>

            <div className="card p-5">
              <div className="mb-3 flex items-center gap-2">
                <Globe2 className="h-4 w-4 text-sky-600" />
                <h3 className="text-sm font-semibold">Location &amp; Contact</h3>
              </div>
              <dl>
                <DetailRow label="Country" value={countryLabel(profile.country)} />
                <DetailRow label="Official Email" value={profile.email} />
                <DetailRow label="Phone" value={profile.phone} />
                <DetailRow label="Address" value={profile.address} />
              </dl>
            </div>

            <div className="card p-5">
              <div className="mb-3 flex items-center gap-2">
                <Landmark className="h-4 w-4 text-emerald-600" />
                <h3 className="text-sm font-semibold">Financial &amp; Approvals</h3>
              </div>
              <dl>
                <DetailRow label="Base Currency" value={currencyLabel(profile.base_currency)} />
                <DetailRow label="Supported Currencies" value={Array.isArray(profile.supported_currencies) && profile.supported_currencies.length ? profile.supported_currencies.join(", ") : profile.base_currency} mono />
                <DetailRow label="Fiscal Year Start" value={fiscalLabel(profile.fiscal_year_start_month)} />
                <DetailRow label="NBE / Bank Account" value={profile.nbe_account_no} mono />
                <DetailRow label="PO Approval Limit" value={profile.po_approval_limit} mono />
                <DetailRow label="Misc Cost Limit" value={profile.misc_cost_approval_limit} mono />
                <DetailRow label="Authorized Signatory" value={profile.signature_name} />
              </dl>
            </div>
          </div>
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
