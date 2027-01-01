"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";
import { BUSINESS_TYPES, FISCAL_MONTHS, TRADE_COUNTRIES, TRADE_CURRENCIES } from "@/lib/companyOptions";

interface CompanyRow {
  id: string;
  name: string;
  registration_no: string;
  business_type: string;
  address: string;
  country: string;
  email: string;
  phone: string;
  base_currency: string;
  supported_currencies: string[];
  fiscal_year_start_month: number;
  tin: string;
  trade_licence_no: string;
  trade_licence_expiry: string | null;
  nbe_account_no: string;
  bin: string;
  erc_no: string;
  irc_no: string;
  signature_name: string;
  po_approval_limit: string;
  misc_cost_approval_limit: string;
  status: string;
  suspended_reason: string;
  subscription_plan: string | null;
  subscription_status: string | null;
  employee_count: number;
  branch_count: number;
  created_at?: string;
}
interface UsageData {
  company: CompanyRow;
  employees: number;
  branches: number;
  departments: number;
  warehouses: number;
  import_requests: number;
  purchase_orders: number;
  sales_orders: number;
  shipments: number;
  storage_bytes: number;
  branch_list?: { id: string; name: string; code: string; status: string; email: string; phone: string }[];
  department_list?: { id: string; name: string; code: string; status: string }[];
  user_list?: { id: string; role: string; is_active: boolean; user__name: string; user__email: string; user__is_active: boolean }[];
  document_list?: { id: string; title: string; doc_type: string; reference_no: string; verified: boolean; created_at: string }[];
}
interface PlanOption { id: string; name: string; }

export default function PlatformCompaniesPage() {
  const [rows, setRows] = useState<CompanyRow[]>([]);
  const [plans, setPlans] = useState<PlanOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const emptyCompanyForm = {
    name: "",
    registration_no: "",
    business_type: "import_export",
    tin: "",
    trade_licence_no: "",
    trade_licence_expiry: "",
    nbe_account_no: "",
    bin: "",
    erc_no: "",
    irc_no: "",
    email: "",
    phone: "",
    country: "ET",
    address: "",
    base_currency: "ETB",
    supported_currencies: "ETB, USD, EUR",
    fiscal_year_start_month: 1,
    po_approval_limit: "50000.00",
    misc_cost_approval_limit: "500.00",
    signature_name: "",
    admin_name: "",
    admin_email: "",
    admin_password: "",
    plan_id: "",
  };

  const [createOpen, setCreateOpen] = useState(false);
  const [newCo, setNewCo] = useState(emptyCompanyForm);
  const [editTarget, setEditTarget] = useState<CompanyRow | null>(null);
  const [editCo, setEditCo] = useState(emptyCompanyForm);

  const [suspendTarget, setSuspendTarget] = useState<CompanyRow | null>(null);
  const [reason, setReason] = useState("");
  const [usage, setUsage] = useState<UsageData | null>(null);
  const [detailTab, setDetailTab] = useState<"overview" | "usage" | "branches" | "users" | "docs">("overview");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<CompanyRow>>("platform/companies"),
      api.get<PagedResponse<PlanOption>>("platform/plans").catch(() => ({ results: [] } as unknown as PagedResponse<PlanOption>)),
    ])
      .then(([d, p]) => { setRows(unwrapList(d)); setPlans(unwrapList(p)); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const filtered = rows.filter((c) => {
    const matchStatus = statusFilter === "all" || c.status === statusFilter;
    const q = search.trim().toLowerCase();
    const matchQ =
      !q ||
      c.name.toLowerCase().includes(q) ||
      (c.tin || "").toLowerCase().includes(q) ||
      (c.registration_no || "").toLowerCase().includes(q) ||
      (c.email || "").toLowerCase().includes(q);
    return matchStatus && matchQ;
  });

  const buildPayload = (form: typeof emptyCompanyForm) => ({
    ...form,
    trade_licence_expiry: form.trade_licence_expiry || null,
    supported_currencies: form.supported_currencies
      .split(",")
      .map((s) => s.trim().toUpperCase())
      .filter(Boolean),
  });

  const handleCreate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("platform/companies", buildPayload(newCo));
      setSuccess(`Company "${newCo.name}" created and activated.`);
      setCreateOpen(false);
      setNewCo(emptyCompanyForm);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const openEdit = (c: CompanyRow) => {
    setEditTarget(c);
    setEditCo({
      ...emptyCompanyForm,
      name: c.name || "",
      registration_no: c.registration_no || "",
      business_type: c.business_type || "import_export",
      tin: c.tin || "",
      trade_licence_no: c.trade_licence_no || "",
      trade_licence_expiry: c.trade_licence_expiry || "",
      nbe_account_no: c.nbe_account_no || "",
      bin: c.bin || "",
      erc_no: c.erc_no || "",
      irc_no: c.irc_no || "",
      email: c.email || "",
      phone: c.phone || "",
      country: c.country || "ET",
      address: c.address || "",
      base_currency: c.base_currency || "ETB",
      supported_currencies: Array.isArray(c.supported_currencies) && c.supported_currencies.length ? c.supported_currencies.join(", ") : "ETB, USD",
      fiscal_year_start_month: c.fiscal_year_start_month || 1,
      po_approval_limit: c.po_approval_limit || "50000.00",
      misc_cost_approval_limit: c.misc_cost_approval_limit || "500.00",
      signature_name: c.signature_name || "",
    });
  };

  const handleEdit = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!editTarget) return;
    setError("");
    try {
      const { admin_name: _an, admin_email: _ae, admin_password: _ap, plan_id: _pid, ...patchData } = buildPayload(editCo);
      await api.patch(`platform/companies/${editTarget.id}`, patchData);
      setSuccess(`Company "${editCo.name}" updated.`);
      setEditTarget(null);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const handleSuspend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!suspendTarget) return;
    setError("");
    try {
      await api.post(`platform/companies/${suspendTarget.id}/suspend`, { reason });
      setSuccess(`${suspendTarget.name} suspended.`);
      setSuspendTarget(null);
      setReason("");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const handleActivate = async (row: CompanyRow) => {
    setError("");
    try {
      await api.post(`platform/companies/${row.id}/activate`);
      setSuccess(`${row.name} activated.`);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const inspectUsage = async (row: CompanyRow) => {
    try {
      const data = await api.get<UsageData>(`platform/companies/${row.id}/usage`);
      setDetailTab("overview");
      setUsage(data);
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Companies"
        subtitle="Create, inspect, suspend, or reactivate tenant company workspaces"
        actions={<button className="btn-primary" onClick={() => setCreateOpen(true)}>New Company</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex flex-wrap gap-3">
        <input className="input max-w-xs" placeholder="Search company or TIN..." value={search} onChange={(e) => setSearch(e.target.value)} />
        <select className="input w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
          <option value="all">All Statuses</option>
          <option value="active">Active</option>
          <option value="suspended">Suspended</option>
        </select>
      </div>

      {loading ? <LoadingState /> : filtered.length === 0 ? <EmptyState title="No companies match your filter" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Company</th><th>Country</th><th>TIN</th><th>Plan</th><th>Employees</th><th>Branches</th><th>Status</th><th className="text-right">Actions</th></tr>
            </thead>
            <tbody>
              {filtered.map((c) => (
                <tr key={c.id}>
                  <td className="font-semibold">{c.name}</td>
                  <td>{c.country}</td>
                  <td className="font-mono text-xs">{c.tin || "—"}</td>
                  <td className="text-xs">{c.subscription_plan || "Default"}</td>
                  <td>{c.employee_count}</td>
                  <td>{c.branch_count}</td>
                  <td><StatusBadge status={c.status} /></td>
                  <td className="space-x-1.5 text-right">
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => inspectUsage(c)}>Details &amp; Usage</button>
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => openEdit(c)}>Edit</button>
                    {c.status === "active" ? (
                      <button className="btn-secondary px-2.5 py-1 text-xs text-rose-600" onClick={() => setSuspendTarget(c)}>Suspend</button>
                    ) : (
                      <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => handleActivate(c)}>Activate</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={createOpen} title="Create Company Workspace" onClose={() => setCreateOpen(false)} wide>
        <form onSubmit={handleCreate} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Legal &amp; Registration</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className="label">Company Name *</label><input className="input" required value={newCo.name} onChange={(e) => setNewCo({ ...newCo, name: e.target.value })} placeholder="Abyssinia Trade PLC" /></div>
              <div><label className="label">Registration No.</label><input className="input" value={newCo.registration_no} onChange={(e) => setNewCo({ ...newCo, registration_no: e.target.value })} placeholder="REG-2027-001" /></div>
              <div>
                <label className="label">Business Type</label>
                <select className="input" value={newCo.business_type} onChange={(e) => setNewCo({ ...newCo, business_type: e.target.value })}>
                  {BUSINESS_TYPES.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
                </select>
              </div>
              <div><label className="label">TIN / Tax ID</label><input className="input" value={newCo.tin} onChange={(e) => setNewCo({ ...newCo, tin: e.target.value })} placeholder="0012345678" /></div>
              <div><label className="label">Trade Licence No.</label><input className="input" value={newCo.trade_licence_no} onChange={(e) => setNewCo({ ...newCo, trade_licence_no: e.target.value })} /></div>
              <div><label className="label">Trade Licence Expiry</label><input className="input" type="date" value={newCo.trade_licence_expiry} onChange={(e) => setNewCo({ ...newCo, trade_licence_expiry: e.target.value })} /></div>
              <div><label className="label">BIN (Optional)</label><input className="input" value={newCo.bin} onChange={(e) => setNewCo({ ...newCo, bin: e.target.value })} /></div>
              <div><label className="label">ERC / IRC No.</label><input className="input" value={newCo.erc_no} onChange={(e) => setNewCo({ ...newCo, erc_no: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Contact &amp; Location</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className="label">Official Email</label><input className="input" type="email" value={newCo.email} onChange={(e) => setNewCo({ ...newCo, email: e.target.value })} placeholder="info@company.com" /></div>
              <div><label className="label">Phone</label><input className="input" value={newCo.phone} onChange={(e) => setNewCo({ ...newCo, phone: e.target.value })} placeholder="+251 11 000 0000" /></div>
              <div>
                <label className="label">Country</label>
                <select className="input" value={newCo.country} onChange={(e) => setNewCo({ ...newCo, country: e.target.value })}>
                  {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div className="sm:col-span-3"><label className="label">Registered Address</label><input className="input" value={newCo.address} onChange={(e) => setNewCo({ ...newCo, address: e.target.value })} placeholder="Bole Sub-City, Addis Ababa" /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Financial &amp; Trade Settings</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div>
                <label className="label">Base Currency</label>
                <select className="input" value={newCo.base_currency} onChange={(e) => setNewCo({ ...newCo, base_currency: e.target.value })}>
                  {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div><label className="label">Supported Currencies</label><input className="input" value={newCo.supported_currencies} onChange={(e) => setNewCo({ ...newCo, supported_currencies: e.target.value })} placeholder="ETB, USD, EUR" /></div>
              <div>
                <label className="label">Fiscal Start Month</label>
                <select className="input" value={newCo.fiscal_year_start_month} onChange={(e) => setNewCo({ ...newCo, fiscal_year_start_month: Number(e.target.value) || 1 })}>
                  {FISCAL_MONTHS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
              </div>
              <div><label className="label">NBE / Bank Account No.</label><input className="input" value={newCo.nbe_account_no} onChange={(e) => setNewCo({ ...newCo, nbe_account_no: e.target.value })} /></div>
              <div><label className="label">PO Approval Limit</label><input className="input" type="number" step="0.01" value={newCo.po_approval_limit} onChange={(e) => setNewCo({ ...newCo, po_approval_limit: e.target.value })} /></div>
              <div><label className="label">Misc Cost Limit</label><input className="input" type="number" step="0.01" value={newCo.misc_cost_approval_limit} onChange={(e) => setNewCo({ ...newCo, misc_cost_approval_limit: e.target.value })} /></div>
              <div className="sm:col-span-3"><label className="label">Authorized Signatory</label><input className="input" value={newCo.signature_name} onChange={(e) => setNewCo({ ...newCo, signature_name: e.target.value })} /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Initial Workspace Admin &amp; Subscription</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div><label className="label">Company Admin Name *</label><input className="input" required value={newCo.admin_name} onChange={(e) => setNewCo({ ...newCo, admin_name: e.target.value })} /></div>
              <div><label className="label">Company Admin Email *</label><input className="input" type="email" required value={newCo.admin_email} onChange={(e) => setNewCo({ ...newCo, admin_email: e.target.value })} /></div>
              <div><label className="label">Initial Admin Password *</label><input className="input" type="password" required value={newCo.admin_password} onChange={(e) => setNewCo({ ...newCo, admin_password: e.target.value })} /></div>
              <div>
                <label className="label">Subscription Plan</label>
                <select className="input" value={newCo.plan_id} onChange={(e) => setNewCo({ ...newCo, plan_id: e.target.value })}>
                  <option value="">Default (Unrestricted)</option>
                  {plans.map((p) => <option key={p.id} value={p.id}>{p.name}</option>)}
                </select>
              </div>
            </div>
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setCreateOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Company</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(editTarget)} title={`Edit ${editTarget?.name || "Company"}`} onClose={() => setEditTarget(null)} wide>
        <form onSubmit={handleEdit} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
            <div><label className="label">Company Name *</label><input className="input" required value={editCo.name} onChange={(e) => setEditCo({ ...editCo, name: e.target.value })} /></div>
            <div><label className="label">Registration No.</label><input className="input" value={editCo.registration_no} onChange={(e) => setEditCo({ ...editCo, registration_no: e.target.value })} /></div>
            <div>
              <label className="label">Business Type</label>
              <select className="input" value={editCo.business_type} onChange={(e) => setEditCo({ ...editCo, business_type: e.target.value })}>
                {BUSINESS_TYPES.map((b) => <option key={b.value} value={b.value}>{b.label}</option>)}
              </select>
            </div>
            <div><label className="label">TIN / Tax ID</label><input className="input" value={editCo.tin} onChange={(e) => setEditCo({ ...editCo, tin: e.target.value })} /></div>
            <div><label className="label">Trade Licence No.</label><input className="input" value={editCo.trade_licence_no} onChange={(e) => setEditCo({ ...editCo, trade_licence_no: e.target.value })} /></div>
            <div><label className="label">Trade Licence Expiry</label><input className="input" type="date" value={editCo.trade_licence_expiry} onChange={(e) => setEditCo({ ...editCo, trade_licence_expiry: e.target.value })} /></div>
            <div><label className="label">Official Email</label><input className="input" type="email" value={editCo.email} onChange={(e) => setEditCo({ ...editCo, email: e.target.value })} /></div>
            <div><label className="label">Phone</label><input className="input" value={editCo.phone} onChange={(e) => setEditCo({ ...editCo, phone: e.target.value })} /></div>
            <div>
              <label className="label">Country</label>
              <select className="input" value={editCo.country} onChange={(e) => setEditCo({ ...editCo, country: e.target.value })}>
                {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Base Currency</label>
              <select className="input" value={editCo.base_currency} onChange={(e) => setEditCo({ ...editCo, base_currency: e.target.value })}>
                {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
              </select>
            </div>
            <div className="sm:col-span-2"><label className="label">Address</label><input className="input" value={editCo.address} onChange={(e) => setEditCo({ ...editCo, address: e.target.value })} /></div>
            <div><label className="label">Supported Currencies</label><input className="input" value={editCo.supported_currencies} onChange={(e) => setEditCo({ ...editCo, supported_currencies: e.target.value })} /></div>
            <div>
              <label className="label">Fiscal Start Month</label>
              <select className="input" value={editCo.fiscal_year_start_month} onChange={(e) => setEditCo({ ...editCo, fiscal_year_start_month: Number(e.target.value) || 1 })}>
                {FISCAL_MONTHS.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
              </select>
            </div>
            <div><label className="label">NBE / Bank Account No.</label><input className="input" value={editCo.nbe_account_no} onChange={(e) => setEditCo({ ...editCo, nbe_account_no: e.target.value })} /></div>
            <div><label className="label">PO Approval Limit</label><input className="input" type="number" step="0.01" value={editCo.po_approval_limit} onChange={(e) => setEditCo({ ...editCo, po_approval_limit: e.target.value })} /></div>
            <div><label className="label">Misc Cost Limit</label><input className="input" type="number" step="0.01" value={editCo.misc_cost_approval_limit} onChange={(e) => setEditCo({ ...editCo, misc_cost_approval_limit: e.target.value })} /></div>
            <div><label className="label">Authorized Signatory</label><input className="input" value={editCo.signature_name} onChange={(e) => setEditCo({ ...editCo, signature_name: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setEditTarget(null)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Changes</button>
          </div>
        </form>
      </Modal>

      <Modal open={Boolean(suspendTarget)} title={`Suspend ${suspendTarget?.name || ""}`} onClose={() => setSuspendTarget(null)}>
        <form onSubmit={handleSuspend} className="space-y-4">
          <div>
            <label className="label">Reason for suspension</label>
            <textarea className="input" rows={3} required value={reason} onChange={(e) => setReason(e.target.value)} />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setSuspendTarget(null)}>Cancel</button>
            <button type="submit" className="btn-primary bg-rose-600 hover:bg-rose-700">Confirm Suspend</button>
          </div>
        </form>
      </Modal>

      <SlideOver open={Boolean(usage)} title={usage?.company.name || "Company Usage"} subtitle="Company profile, structure, users & tenant usage" onClose={() => setUsage(null)}>
        {usage && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2 dark:border-slate-800">
              {([
                ["overview", "Overview"],
                ["usage", "Usage"],
                ["branches", `Branches (${usage.branches})`],
                ["users", `Users (${usage.employees})`],
                ["docs", `Docs (${usage.document_list?.length || 0})`],
              ] as const).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setDetailTab(id)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium ${detailTab === id ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}
                >
                  {label}
                </button>
              ))}
            </div>

            {detailTab === "overview" && (
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Company Attributes</p>
                <dl className="grid grid-cols-2 gap-x-3 gap-y-2 text-xs">
                  <div><dt className="text-slate-400">Registration No.</dt><dd className="font-mono font-medium">{usage.company.registration_no || "—"}</dd></div>
                  <div><dt className="text-slate-400">Business Type</dt><dd className="font-medium">{usage.company.business_type || "—"}</dd></div>
                  <div><dt className="text-slate-400">TIN</dt><dd className="font-mono font-medium">{usage.company.tin || "—"}</dd></div>
                  <div><dt className="text-slate-400">Trade Licence</dt><dd className="font-mono font-medium">{usage.company.trade_licence_no || "—"}</dd></div>
                  <div><dt className="text-slate-400">Licence Expiry</dt><dd className="font-mono font-medium">{usage.company.trade_licence_expiry || "—"}</dd></div>
                  <div><dt className="text-slate-400">NBE / Bank Account</dt><dd className="font-mono font-medium">{usage.company.nbe_account_no || "—"}</dd></div>
                  <div><dt className="text-slate-400">Official Email</dt><dd className="font-medium">{usage.company.email || "—"}</dd></div>
                  <div><dt className="text-slate-400">Phone</dt><dd className="font-medium">{usage.company.phone || "—"}</dd></div>
                  <div><dt className="text-slate-400">Country / Currency</dt><dd className="font-medium">{usage.company.country} / {usage.company.base_currency}</dd></div>
                  <div><dt className="text-slate-400">Supported Currencies</dt><dd className="font-mono font-medium">{Array.isArray(usage.company.supported_currencies) && usage.company.supported_currencies.length ? usage.company.supported_currencies.join(", ") : "—"}</dd></div>
                  <div><dt className="text-slate-400">PO Approval Limit</dt><dd className="font-mono font-medium">{usage.company.po_approval_limit || "—"}</dd></div>
                  <div><dt className="text-slate-400">Misc Cost Limit</dt><dd className="font-mono font-medium">{usage.company.misc_cost_approval_limit || "—"}</dd></div>
                  <div><dt className="text-slate-400">Authorized Signatory</dt><dd className="font-medium">{usage.company.signature_name || "—"}</dd></div>
                  <div><dt className="text-slate-400">Subscription</dt><dd className="font-medium">{usage.company.subscription_plan || "Default"} ({usage.company.subscription_status || "active"})</dd></div>
                  <div><dt className="text-slate-400">Fiscal Start Month</dt><dd className="font-medium">Month {usage.company.fiscal_year_start_month || 1}</dd></div>
                  <div><dt className="text-slate-400">Status</dt><dd><StatusBadge status={usage.company.status} /></dd></div>
                  <div className="col-span-2"><dt className="text-slate-400">Address</dt><dd className="font-medium">{usage.company.address || "—"}</dd></div>
                </dl>
              </div>
            )}

            {detailTab === "usage" && (
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Employees</p><p className="text-xl font-bold">{usage.employees}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Branches / Depts</p><p className="text-xl font-bold">{usage.branches} / {usage.departments}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Warehouses</p><p className="text-xl font-bold">{usage.warehouses}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Import Requests</p><p className="text-xl font-bold">{usage.import_requests}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Purchase Orders</p><p className="text-xl font-bold">{usage.purchase_orders}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Sales Orders</p><p className="text-xl font-bold">{usage.sales_orders}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Shipments</p><p className="text-xl font-bold">{usage.shipments}</p></div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800"><p className="text-xs text-slate-500">Storage Used</p><p className="text-xl font-bold">{(usage.storage_bytes / (1024 * 1024)).toFixed(2)} MB</p></div>
              </div>
            )}

            {detailTab === "branches" && (
              <div className="space-y-3 text-xs">
                <p className="font-semibold text-slate-500">Branches ({usage.branch_list?.length || 0})</p>
                {(usage.branch_list || []).length === 0 ? <p className="text-slate-400">No branches configured.</p> : (
                  <div className="space-y-2">
                    {usage.branch_list?.map((b) => (
                      <div key={b.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                        <div><p className="font-semibold">{b.name} ({b.code})</p><p className="text-slate-400">{b.email || b.phone || "—"}</p></div>
                        <StatusBadge status={b.status || "active"} />
                      </div>
                    ))}
                  </div>
                )}
                <p className="pt-2 font-semibold text-slate-500">Departments ({usage.department_list?.length || 0})</p>
                {(usage.department_list || []).length === 0 ? <p className="text-slate-400">No departments configured.</p> : (
                  <div className="flex flex-wrap gap-1.5">
                    {usage.department_list?.map((d) => (
                      <span key={d.id} className="rounded-md bg-slate-100 px-2 py-1 font-medium dark:bg-slate-800">{d.name} ({d.code})</span>
                    ))}
                  </div>
                )}
              </div>
            )}

            {detailTab === "users" && (
              <div className="space-y-2 text-xs">
                {(usage.user_list || []).length === 0 ? <p className="text-slate-400">No users in this workspace.</p> : (
                  usage.user_list?.map((u) => (
                    <div key={u.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                      <div><p className="font-semibold">{u.user__name}</p><p className="text-slate-400">{u.user__email} · {u.role}</p></div>
                      <StatusBadge status={u.is_active && u.user__is_active ? "active" : "inactive"} />
                    </div>
                  ))
                )}
              </div>
            )}

            {detailTab === "docs" && (
              <div className="space-y-2 text-xs">
                {(usage.document_list || []).length === 0 ? <p className="text-slate-400">No company documents uploaded.</p> : (
                  usage.document_list?.map((d) => (
                    <div key={d.id} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 dark:border-slate-800">
                      <div><p className="font-semibold">{d.title}</p><p className="font-mono text-slate-400">{d.doc_type}</p></div>
                      <span className="text-slate-400">{new Date(d.created_at).toLocaleDateString()}</span>
                    </div>
                  ))
                )}
              </div>
            )}
          </div>
        )}
      </SlideOver>
    </PlatformAdminShell>
  );
}
