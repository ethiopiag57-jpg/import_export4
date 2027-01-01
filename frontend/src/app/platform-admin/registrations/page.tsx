"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface RegistrationRow {
  id: string;
  company_name: string;
  registration_no: string;
  business_type?: string;
  tin: string;
  trade_licence_no: string;
  country: string;
  base_currency?: string;
  address: string;
  admin_name: string;
  admin_email: string;
  company_email: string;
  company_phone: string;
  status: string;
  review_reason: string;
  requested_plan_name: string | null;
  documents?: { name?: string; reference?: string; url_or_key?: string }[];
  history: { action: string; actor: string; note: string; at: string }[];
  created_at: string;
}

export default function PlatformRegistrationsPage() {
  const [rows, setRows] = useState<RegistrationRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selected, setSelected] = useState<RegistrationRow | null>(null);
  const [inspecting, setInspecting] = useState<RegistrationRow | null>(null);
  const [actionType, setActionType] = useState<"approve" | "reject" | "request-info" | null>(null);
  const [reason, setReason] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");
  const [search, setSearch] = useState("");

  const load = () => {
    setLoading(true);
    api
      .get<PagedResponse<RegistrationRow>>("platform/registrations")
      .then((d) => setRows(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const submitDecision = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected || !actionType) return;
    setError("");
    try {
      const res = await api.post<{ temporary_admin_password?: string }>(`platform/registrations/${selected.id}/${actionType}`, { reason });
      const extra = res?.temporary_admin_password ? ` Temp admin password: ${res.temporary_admin_password}` : "";
      setSuccess(`Registration ${actionType} completed for ${selected.company_name}.${extra}`);
      setSelected(null);
      setActionType(null);
      setReason("");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const filtered = rows.filter((r) => {
    const matchStatus = statusFilter === "all" || r.status === statusFilter;
    const q = search.trim().toLowerCase();
    const matchQ =
      !q ||
      r.company_name.toLowerCase().includes(q) ||
      (r.tin || "").toLowerCase().includes(q) ||
      (r.admin_email || "").toLowerCase().includes(q);
    return matchStatus && matchQ;
  });

  return (
    <PlatformAdminShell>
      <PageHeader title="Company Registrations" subtitle="Inspect business registration details, TIN/licences, review history, and approve workspaces" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex flex-wrap items-center gap-3">
        <input className="input max-w-xs" placeholder="Search company, TIN, or applicant..." value={search} onChange={(e) => setSearch(e.target.value)} />
        <div className="flex flex-wrap gap-1.5">
          {[
            ["all", "All"],
            ["pending", "Pending"],
            ["info_requested", "Info Requested"],
            ["approved", "Approved"],
            ["rejected", "Rejected"],
          ].map(([val, label]) => (
            <button
              key={val}
              type="button"
              onClick={() => setStatusFilter(val)}
              className={`rounded-lg px-3 py-1.5 text-xs font-medium ${statusFilter === val ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}
            >
              {label}
            </button>
          ))}
        </div>
      </div>

      {loading ? <LoadingState /> : filtered.length === 0 ? <EmptyState title="No company registration applications" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Company</th><th>TIN / Reg No.</th><th>Applicant</th><th>Plan</th><th>Status</th><th className="text-right">Review</th></tr></thead>
            <tbody>
              {filtered.map((r) => (
                <tr key={r.id}>
                  <td className="font-semibold">{r.company_name}<div className="text-xs font-normal text-slate-400">{r.country} · {r.company_email}</div></td>
                  <td className="font-mono text-xs">{r.tin || "—"} / {r.registration_no || "—"}</td>
                  <td className="text-xs">{r.admin_name}<div className="text-slate-400">{r.admin_email}</div></td>
                  <td className="text-xs">{r.requested_plan_name || "—"}</td>
                  <td><StatusBadge status={r.status} /></td>
                  <td className="space-x-1.5 text-right">
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => setInspecting(r)}>Details</button>
                    {r.status !== "approved" && (
                      <>
                        <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => { setSelected(r); setActionType("approve"); }}>Approve</button>
                        <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => { setSelected(r); setActionType("request-info"); }}>Request Info</button>
                        <button className="btn-secondary px-2.5 py-1 text-xs text-rose-600" onClick={() => { setSelected(r); setActionType("reject"); }}>Reject</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <SlideOver open={Boolean(inspecting)} title={inspecting?.company_name || "Application Details"} subtitle={`Status: ${inspecting?.status || ""}`} onClose={() => setInspecting(null)}>
        {inspecting && (
          <div className="space-y-5 text-sm">
            <dl className="space-y-2 rounded-xl border border-slate-200 p-4 dark:border-slate-800">
              <div className="flex justify-between"><dt className="text-slate-500">Registration No.</dt><dd className="font-mono text-xs">{inspecting.registration_no || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Business Type</dt><dd>{inspecting.business_type || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">TIN</dt><dd className="font-mono text-xs">{inspecting.tin || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Trade Licence</dt><dd className="font-mono text-xs">{inspecting.trade_licence_no || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Country / Currency</dt><dd>{inspecting.country} / {inspecting.base_currency || "ETB"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Phone</dt><dd>{inspecting.company_phone || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Address</dt><dd className="text-right">{inspecting.address || "—"}</dd></div>
              <div className="flex justify-between"><dt className="text-slate-500">Requested Plan</dt><dd className="font-semibold">{inspecting.requested_plan_name || "—"}</dd></div>
              {inspecting.review_reason && (
                <div className="flex justify-between"><dt className="text-slate-500">Review Note</dt><dd className="text-right text-amber-600">{inspecting.review_reason}</dd></div>
              )}
            </dl>
            {inspecting.documents && inspecting.documents.length > 0 && (
              <div>
                <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Submitted Documents</h3>
                <div className="space-y-1.5">
                  {inspecting.documents.map((d, i) => (
                    <div key={i} className="flex items-center justify-between rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                      <span className="font-medium">{d.name || "Document"}</span>
                      <span className="font-mono text-slate-500">{d.reference || d.url_or_key || "—"}</span>
                    </div>
                  ))}
                </div>
              </div>
            )}
            <div>
              <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-500">Review History</h3>
              {(!inspecting.history || inspecting.history.length === 0) ? (
                <p className="text-xs text-slate-400">No review events yet.</p>
              ) : (
                <div className="space-y-2">
                  {inspecting.history.map((h, i) => (
                    <div key={i} className="rounded-lg border border-slate-200 p-2.5 text-xs dark:border-slate-800">
                      <div className="flex justify-between font-semibold"><span className="capitalize">{h.action}</span><span className="text-slate-400">{new Date(h.at).toLocaleString()}</span></div>
                      <p className="text-slate-500">{h.actor} — {h.note}</p>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        )}
      </SlideOver>

      <Modal
        open={Boolean(selected && actionType)}
        title={`${actionType === "approve" ? "Approve" : actionType === "reject" ? "Reject" : "Request Info"} — ${selected?.company_name || ""}`}
        onClose={() => { setSelected(null); setActionType(null); }}
      >
        <form onSubmit={submitDecision} className="space-y-4">
          {actionType !== "approve" && (
            <div>
              <label className="label">Reason / Requested Information</label>
              <textarea className="input" rows={3} required value={reason} onChange={(e) => setReason(e.target.value)} />
            </div>
          )}
          {actionType === "approve" && (
            <p className="text-sm text-slate-600 dark:text-slate-300">
              Approving will create an active company workspace, default settings, and a Company Admin account for <strong>{selected?.admin_email}</strong>.
            </p>
          )}
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => { setSelected(null); setActionType(null); }}>Cancel</button>
            <button type="submit" className="btn-primary">Confirm</button>
          </div>
        </form>
      </Modal>
    </PlatformAdminShell>
  );
}
