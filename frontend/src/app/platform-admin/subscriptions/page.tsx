"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface PlanRow {
  id: string;
  code: string;
  name: string;
  max_employees: number | null;
  max_branches: number | null;
  features: Record<string, boolean>;
  monthly_price: string | null;
  currency: string;
  is_active: boolean;
  active_companies: number;
}
interface SubRow {
  id: string;
  company: string;
  company_name: string;
  plan: string;
  plan_name: string;
  status: string;
  starts_at: string;
  ends_at: string | null;
}
interface CompanyOption { id: string; name: string; }

export default function PlatformSubscriptionsPage() {
  const [tab, setTab] = useState<"plans" | "subscriptions">("plans");
  const [plans, setPlans] = useState<PlanRow[]>([]);
  const [subs, setSubs] = useState<SubRow[]>([]);
  const [companies, setCompanies] = useState<CompanyOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [assignOpen, setAssignOpen] = useState(false);
  const [assignForm, setAssignForm] = useState({ company: "", plan: "", status: "active", starts_at: new Date().toISOString().slice(0, 10) });
  const [form, setForm] = useState({ code: "", name: "", max_employees: "10", max_branches: "3", monthly_price: "", currency: "USD" });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<PlanRow>>("platform/plans"),
      api.get<PagedResponse<SubRow>>("platform/subscriptions"),
      api.get<PagedResponse<CompanyOption>>("platform/companies"),
    ])
      .then(([p, s, c]) => { setPlans(unwrapList(p)); setSubs(unwrapList(s)); setCompanies(unwrapList(c)); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const createPlan = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("platform/plans", {
        code: form.code,
        name: form.name,
        max_employees: form.max_employees ? Number(form.max_employees) : null,
        max_branches: form.max_branches ? Number(form.max_branches) : null,
        monthly_price: form.monthly_price || null,
        currency: form.currency,
        features: { import: true, export: true, logistics: true, reporting: true, integrations: true },
      });
      setSuccess("Subscription plan created.");
      setOpen(false);
      setForm({ code: "", name: "", max_employees: "10", max_branches: "3", monthly_price: "", currency: "USD" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const assignSubscription = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const existing = subs.find((s) => s.company === assignForm.company);
      if (existing) {
        await api.patch(`platform/subscriptions/${existing.id}`, {
          plan: assignForm.plan,
          status: assignForm.status,
          starts_at: assignForm.starts_at,
        });
      } else {
        await api.post("platform/subscriptions", assignForm);
      }
      setSuccess("Company subscription updated.");
      setAssignOpen(false);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Subscriptions & Plans"
        subtitle="Configure plan limits, feature access, and assign company subscriptions"
        actions={
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={() => setAssignOpen(true)}>Assign to Company</button>
            <button className="btn-primary" onClick={() => setOpen(true)}>New Plan</button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "plans", label: "Plans", count: plans.length },
          { key: "subscriptions", label: "Company Subscriptions", count: subs.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? <LoadingState /> : tab === "plans" ? (
        plans.length === 0 ? <EmptyState title="No subscription plans configured" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Code</th><th>Plan</th><th>Max Employees</th><th>Max Branches</th><th>Price</th><th>Active Companies</th></tr></thead>
              <tbody>
                {plans.map((p) => (
                  <tr key={p.id}>
                    <td className="font-mono text-xs">{p.code}</td>
                    <td className="font-semibold">{p.name}</td>
                    <td>{p.max_employees ?? "Unlimited"}</td>
                    <td>{p.max_branches ?? "Unlimited"}</td>
                    <td>{p.monthly_price ? `${p.currency} ${p.monthly_price}` : "Custom"}</td>
                    <td>{p.active_companies}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : subs.length === 0 ? <EmptyState title="No active subscriptions" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Company</th><th>Plan</th><th>Status</th><th>Start</th><th>End</th></tr></thead>
            <tbody>
              {subs.map((s) => (
                <tr key={s.id}>
                  <td className="font-semibold">{s.company_name}</td>
                  <td>{s.plan_name}</td>
                  <td><StatusBadge status={s.status} /></td>
                  <td className="text-xs">{s.starts_at}</td>
                  <td className="text-xs">{s.ends_at || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="Create Subscription Plan" onClose={() => setOpen(false)}>
        <form onSubmit={createPlan} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div><label className="label">Code</label><input className="input" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value })} placeholder="professional" /></div>
            <div><label className="label">Name</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Professional" /></div>
            <div><label className="label">Max Employees</label><input className="input" type="number" value={form.max_employees} onChange={(e) => setForm({ ...form, max_employees: e.target.value })} /></div>
            <div><label className="label">Max Branches</label><input className="input" type="number" value={form.max_branches} onChange={(e) => setForm({ ...form, max_branches: e.target.value })} /></div>
            <div><label className="label">Monthly Price (optional)</label><input className="input" type="number" step="0.01" value={form.monthly_price} onChange={(e) => setForm({ ...form, monthly_price: e.target.value })} /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={form.currency} onChange={(e) => setForm({ ...form, currency: e.target.value.toUpperCase() })} /></div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Plan</button>
          </div>
        </form>
      </Modal>

      <Modal open={assignOpen} title="Assign Subscription to Company" onClose={() => setAssignOpen(false)}>
        <form onSubmit={assignSubscription} className="space-y-4">
          <div>
            <label className="label">Company</label>
            <select className="input" required value={assignForm.company} onChange={(e) => setAssignForm({ ...assignForm, company: e.target.value })}>
              <option value="">Select company...</option>
              {companies.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
            </select>
          </div>
          <div>
            <label className="label">Plan</label>
            <select className="input" required value={assignForm.plan} onChange={(e) => setAssignForm({ ...assignForm, plan: e.target.value })}>
              <option value="">Select plan...</option>
              {plans.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.code})</option>)}
            </select>
          </div>
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Status</label>
              <select className="input" value={assignForm.status} onChange={(e) => setAssignForm({ ...assignForm, status: e.target.value })}>
                <option value="active">Active</option>
                <option value="trial">Trial</option>
                <option value="past_due">Past Due</option>
                <option value="cancelled">Cancelled</option>
              </select>
            </div>
            <div>
              <label className="label">Starts At</label>
              <input className="input" type="date" required value={assignForm.starts_at} onChange={(e) => setAssignForm({ ...assignForm, starts_at: e.target.value })} />
            </div>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setAssignOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Subscription</button>
          </div>
        </form>
      </Modal>
    </PlatformAdminShell>
  );
}
