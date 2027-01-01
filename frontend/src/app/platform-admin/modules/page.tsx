"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface ModuleRow {
  id: string;
  code: string;
  name: string;
  description: string;
  is_enabled: boolean;
  sort_order: number;
}
interface PlanMatrix {
  id: string;
  code: string;
  name: string;
  is_active: boolean;
  features: Record<string, boolean>;
}
interface CompanyMatrix {
  id: string;
  name: string;
  status: string;
  plan_id: string | null;
  plan_name: string;
  plan_features: Record<string, boolean>;
  module_overrides: Record<string, boolean>;
}
interface MatrixResponse {
  modules: ModuleRow[];
  plans: PlanMatrix[];
  companies: CompanyMatrix[];
}

export default function PlatformModulesPage() {
  const [tab, setTab] = useState<"global" | "plans" | "companies">("global");
  const [rows, setRows] = useState<ModuleRow[]>([]);
  const [plans, setPlans] = useState<PlanMatrix[]>([]);
  const [companies, setCompanies] = useState<CompanyMatrix[]>([]);
  const [selectedCompanyId, setSelectedCompanyId] = useState("");
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () => {
    setLoading(true);
    api
      .get<MatrixResponse>("platform/modules/matrix")
      .then((d) => {
        setRows(d.modules || []);
        setPlans(d.plans || []);
        setCompanies(d.companies || []);
        if (!selectedCompanyId && d.companies?.length) {
          setSelectedCompanyId(d.companies[0].id);
        }
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const seedDefaults = async () => {
    setError("");
    try {
      const res = await api.post<{ created: number }>("platform/modules/seed-defaults");
      setSuccess(`Seeded ${res.created} platform module(s).`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const toggleGlobal = async (m: ModuleRow) => {
    setError("");
    try {
      await api.post(`platform/modules/${m.id}/toggle`);
      setSuccess(`${m.name} ${m.is_enabled ? "disabled" : "enabled"} platform-wide.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const togglePlanFeature = async (plan: PlanMatrix, moduleCode: string, current: boolean) => {
    setError("");
    try {
      await api.post("platform/modules/set-plan-feature", {
        plan_id: plan.id,
        module_code: moduleCode,
        enabled: !current,
      });
      setSuccess(`${plan.name}: "${moduleCode}" set to ${!current ? "Active" : "Inactive"}.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const setCompanyModule = async (company: CompanyMatrix, moduleCode: string, state: "default" | "enabled" | "disabled") => {
    setError("");
    try {
      await api.post("platform/modules/set-company-module", {
        company_id: company.id,
        module_code: moduleCode,
        state,
      });
      setSuccess(`${company.name}: "${moduleCode}" updated to ${state}.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const selectedCompany = companies.find((c) => c.id === selectedCompanyId) || null;

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Module Management"
        subtitle="Configure module availability globally, by subscription plan (Basic / Professional / Enterprise), and by company"
        actions={<button className="btn-secondary" onClick={seedDefaults}>Seed Default Modules</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex flex-wrap gap-2">
        {([
          ["global", "Global Platform Modules"],
          ["plans", "By Subscription Plan (Basic / Intermediate / Enterprise)"],
          ["companies", "By Company"],
        ] as const).map(([id, label]) => (
          <button
            key={id}
            type="button"
            onClick={() => setTab(id)}
            className={`rounded-xl px-4 py-2 text-xs font-semibold transition ${tab === id ? "bg-brand-600 text-white shadow-sm" : "bg-white text-slate-600 ring-1 ring-slate-200 hover:bg-slate-50 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}
          >
            {label}
          </button>
        ))}
      </div>

      {loading ? <LoadingState /> : rows.length === 0 ? (
        <EmptyState title="No platform modules seeded" description="Click 'Seed Default Modules' to register the 12 core T Docs modules." />
      ) : tab === "global" ? (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Module</th><th>Description</th><th>Status</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {rows.map((m) => (
                <tr key={m.id}>
                  <td className="font-mono text-xs font-semibold">{m.code}</td>
                  <td className="font-semibold">{m.name}</td>
                  <td className="text-xs text-slate-500">{m.description}</td>
                  <td><StatusBadge status={m.is_enabled ? "active" : "cancelled"} /></td>
                  <td className="text-right">
                    <button
                      className={`px-3 py-1 text-xs ${m.is_enabled ? "btn-secondary text-rose-600" : "btn-primary"}`}
                      onClick={() => toggleGlobal(m)}
                    >
                      {m.is_enabled ? "Disable" : "Enable"}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      ) : tab === "plans" ? (
        plans.length === 0 ? (
          <EmptyState title="No subscription plans found" description="Create plans under Subscription Management first." />
        ) : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Module</th>
                  {plans.map((p) => (
                    <th key={p.id} className="text-center">{p.name}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((m) => (
                  <tr key={m.id}>
                    <td>
                      <div className="font-semibold">{m.name}</div>
                      <div className="font-mono text-[11px] text-slate-400">{m.code}</div>
                    </td>
                    {plans.map((p) => {
                      const active = p.features && m.code in p.features ? Boolean(p.features[m.code]) : true;
                      return (
                        <td key={p.id} className="text-center">
                          <button
                            type="button"
                            onClick={() => togglePlanFeature(p, m.code, active)}
                            className={`rounded-lg px-3 py-1 text-xs font-semibold ${active ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200 hover:bg-emerald-100 dark:bg-emerald-950/40 dark:text-emerald-300" : "bg-rose-50 text-rose-700 ring-1 ring-rose-200 hover:bg-rose-100 dark:bg-rose-950/40 dark:text-rose-300"}`}
                          >
                            {active ? "Active" : "Inactive"}
                          </button>
                        </td>
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : (
        <div className="space-y-4">
          <div className="card flex flex-wrap items-center justify-between gap-4 p-4">
            <div className="flex items-center gap-3">
              <label className="text-xs font-semibold uppercase tracking-wider text-slate-500">Company</label>
              <select className="input w-72" value={selectedCompanyId} onChange={(e) => setSelectedCompanyId(e.target.value)}>
                {companies.map((c) => (
                  <option key={c.id} value={c.id}>{c.name} ({c.plan_name})</option>
                ))}
              </select>
            </div>
            {selectedCompany && (
              <div className="flex items-center gap-2 text-xs">
                <span className="text-slate-500">Current Plan:</span>
                <span className="font-semibold text-brand-600">{selectedCompany.plan_name}</span>
                <StatusBadge status={selectedCompany.status} />
              </div>
            )}
          </div>

          {selectedCompany && (
            <div className="card table-wrap">
              <table className="data-table">
                <thead>
                  <tr><th>Module</th><th>Global</th><th>Plan Default</th><th>Effective Access</th><th className="text-right">Company Override</th></tr>
                </thead>
                <tbody>
                  {rows.map((m) => {
                    const planDefault = selectedCompany.plan_features && m.code in selectedCompany.plan_features ? Boolean(selectedCompany.plan_features[m.code]) : true;
                    const hasOverride = selectedCompany.module_overrides && m.code in selectedCompany.module_overrides;
                    const overrideState: "default" | "enabled" | "disabled" = hasOverride
                      ? selectedCompany.module_overrides[m.code] ? "enabled" : "disabled"
                      : "default";
                    const effective = m.is_enabled && (hasOverride ? selectedCompany.module_overrides[m.code] : planDefault);
                    return (
                      <tr key={m.id}>
                        <td>
                          <div className="font-semibold">{m.name}</div>
                          <div className="font-mono text-[11px] text-slate-400">{m.code}</div>
                        </td>
                        <td><StatusBadge status={m.is_enabled ? "active" : "cancelled"} /></td>
                        <td className="text-xs">{planDefault ? "Active" : "Inactive"}</td>
                        <td><StatusBadge status={effective ? "active" : "cancelled"} /></td>
                        <td className="text-right">
                          <select
                            className="input inline-block w-40 py-1 text-xs"
                            value={overrideState}
                            onChange={(e) => setCompanyModule(selectedCompany, m.code, e.target.value as "default" | "enabled" | "disabled")}
                          >
                            <option value="default">Inherit Plan ({planDefault ? "Active" : "Inactive"})</option>
                            <option value="enabled">Force Active</option>
                            <option value="disabled">Force Inactive</option>
                          </select>
                        </td>
                      </tr>
                    );
                  })}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </PlatformAdminShell>
  );
}
