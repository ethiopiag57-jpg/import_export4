"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface ChartItem {
  label: string;
  value: number;
  color: string;
}
interface RoleDistItem {
  role: string;
  count: number;
}
interface ActivityItem {
  id: string;
  action: string;
  actor_email: string | null;
  object_type: string;
  at: string;
}
interface CompanyDash {
  company: {
    name: string;
    country: string;
    base_currency: string;
    status: string;
    tin: string;
    registration_no: string;
    business_type?: string;
    trade_licence_no?: string;
  };
  employees_count: number;
  branches_count: number;
  departments_count: number;
  warehouses_count: number;
  documents_count: number;
  roles_count?: number;
  pending_invitations_count?: number;
  partners_count?: number;
  products_count?: number;
  import_requests_count?: number;
  purchase_orders_count?: number;
  sales_orders_count?: number;
  shipments_count?: number;
  role_distribution?: RoleDistItem[];
  operations_chart?: ChartItem[];
  recent_activities?: ActivityItem[];
  subscription: { plan_name: string; status: string; max_employees: number | null; max_branches: number | null } | null;
}

function UsageBar({ used, limit }: { used: number; limit: number | null }) {
  if (!limit) return <p className="mt-1 text-[11px] text-emerald-600">Unlimited</p>;
  const pct = Math.min(100, Math.round((used / limit) * 100));
  return (
    <div className="mt-2">
      <div className="h-1.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
        <div
          className={`h-full rounded-full ${pct >= 90 ? "bg-rose-500" : pct >= 70 ? "bg-amber-500" : "bg-brand-600"}`}
          style={{ width: `${pct}%` }}
        />
      </div>
      <p className="mt-1 text-[11px] text-slate-400">{used} of {limit} used ({pct}%)</p>
    </div>
  );
}

function DonutGauge({ label, used, limit, color }: { label: string; used: number; limit: number | null; color: string }) {
  const pct = limit ? Math.min(100, Math.round((used / limit) * 100)) : 100;
  const r = 34;
  const c = 2 * Math.PI * r;
  const offset = c - (pct / 100) * c;
  return (
    <div className="flex flex-col items-center gap-2">
      <div className="relative h-24 w-24">
        <svg viewBox="0 0 88 88" className="h-24 w-24 -rotate-90">
          <circle cx="44" cy="44" r={r} fill="none" stroke="currentColor" strokeWidth="9" className="text-slate-100 dark:text-slate-800" />
          <circle
            cx="44"
            cy="44"
            r={r}
            fill="none"
            stroke={color}
            strokeWidth="9"
            strokeLinecap="round"
            strokeDasharray={c}
            strokeDashoffset={offset}
            className="transition-all duration-500"
          />
        </svg>
        <div className="absolute inset-0 flex flex-col items-center justify-center">
          <span className="text-base font-bold text-slate-900 dark:text-white">{limit ? `${pct}%` : "∞"}</span>
          <span className="text-[10px] text-slate-400">{used}{limit ? `/${limit}` : ""}</span>
        </div>
      </div>
      <p className="text-xs font-medium text-slate-600 dark:text-slate-300">{label}</p>
    </div>
  );
}

export default function CompanyDashboardPage() {
  const [data, setData] = useState<CompanyDash | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get<CompanyDash>("company/dashboard")
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const ops = data?.operations_chart || [];
  const maxOp = Math.max(1, ...ops.map((o) => o.value));
  const rolesDist = data?.role_distribution || [];
  const totalRoleUsers = Math.max(1, rolesDist.reduce((s, r) => s + r.count, 0));

  return (
    <AppShell>
      <PageHeader
        title={data?.company.name || "Company Workspace"}
        subtitle="Live analytics, trade operations graphs, capacity gauges, roles & audit activity"
        badge={data?.company.status?.toUpperCase()}
        actions={
          <>
            <Link href="/company/employees" className="btn-secondary">Manage Employees</Link>
            <Link href="/company/roles" className="btn-secondary">Roles &amp; Permissions</Link>
            <Link href="/company/profile" className="btn-primary">Edit Profile</Link>
          </>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      {loading ? <LoadingState /> : data ? (
        <div className="space-y-6">
          {/* Top KPI Row */}
          <div className="grid grid-cols-2 gap-4 md:grid-cols-4 lg:grid-cols-6">
            <div className="card p-4">
              <p className="text-xs text-slate-500">Employees</p>
              <p className="mt-1 text-2xl font-bold">{data.employees_count}</p>
              <UsageBar used={data.employees_count} limit={data.subscription?.max_employees ?? null} />
            </div>
            <div className="card p-4">
              <p className="text-xs text-slate-500">Branches</p>
              <p className="mt-1 text-2xl font-bold">{data.branches_count}</p>
              <UsageBar used={data.branches_count} limit={data.subscription?.max_branches ?? null} />
            </div>
            <div className="card p-4"><p className="text-xs text-slate-500">Departments</p><p className="mt-1 text-2xl font-bold">{data.departments_count}</p><p className="mt-1 text-[11px] text-slate-400">Active teams</p></div>
            <div className="card p-4"><p className="text-xs text-slate-500">Active Roles</p><p className="mt-1 text-2xl font-bold">{data.roles_count ?? 0}</p><p className="mt-1 text-[11px] text-slate-400">Dynamic RBAC</p></div>
            <div className="card p-4"><p className="text-xs text-slate-500">Pending Invites</p><p className="mt-1 text-2xl font-bold">{data.pending_invitations_count ?? 0}</p><p className="mt-1 text-[11px] text-amber-600">Awaiting signup</p></div>
            <div className="card p-4"><p className="text-xs text-slate-500">Warehouses</p><p className="mt-1 text-2xl font-bold">{data.warehouses_count}</p><p className="mt-1 text-[11px] text-slate-400">{data.documents_count} docs</p></div>
          </div>

          {/* Graphs Row */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Bar Chart: Trade Operations */}
            <div className="card p-5 lg:col-span-2">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-sm font-semibold">Trade Operations Overview</h2>
                  <p className="text-xs text-slate-500">Live record counts across your workspace modules</p>
                </div>
                <span className="rounded-md bg-slate-100 px-2 py-0.5 text-[11px] font-medium text-slate-500 dark:bg-slate-800">Live DB</span>
              </div>
              <div className="flex h-52 items-end gap-3 pt-6">
                {ops.map((item) => {
                  const pct = Math.max(6, Math.round((item.value / maxOp) * 100));
                  return (
                    <div key={item.label} className="group flex flex-1 flex-col items-center gap-2">
                      <span className="text-xs font-bold text-slate-700 dark:text-slate-200">{item.value}</span>
                      <div className="relative flex h-36 w-full items-end justify-center rounded-t-lg bg-slate-50 dark:bg-slate-800/40">
                        <div
                          className="w-full max-w-[44px] rounded-t-lg transition-all duration-500 group-hover:opacity-85"
                          style={{ height: `${item.value === 0 ? 4 : pct}%`, backgroundColor: item.color }}
                        />
                      </div>
                      <span className="truncate text-center text-[11px] font-medium text-slate-500">{item.label}</span>
                    </div>
                  );
                })}
              </div>
            </div>

            {/* Donut Gauges: Plan Capacity */}
            <div className="card p-5">
              <h2 className="text-sm font-semibold">Plan Capacity</h2>
              <p className="text-xs text-slate-500">Current utilization on {data.subscription?.plan_name || "Default"} plan</p>
              <div className="mt-6 flex items-center justify-around">
                <DonutGauge
                  label="Employees"
                  used={data.employees_count}
                  limit={data.subscription?.max_employees ?? null}
                  color="#4f46e5"
                />
                <DonutGauge
                  label="Branches"
                  used={data.branches_count}
                  limit={data.subscription?.max_branches ?? null}
                  color="#059669"
                />
              </div>
              <div className="mt-5 flex items-center justify-between border-t border-slate-100 pt-3 text-xs dark:border-slate-800">
                <span className="text-slate-500">Subscription Status</span>
                <StatusBadge status={data.subscription?.status || "active"} />
              </div>
            </div>
          </div>

          {/* Role Distribution + Recent Activity + Quick Admin */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            {/* Role Distribution */}
            <div className="card p-5">
              <h2 className="text-sm font-semibold">Team Role Distribution</h2>
              <p className="mb-4 text-xs text-slate-500">Active members grouped by base role</p>
              {rolesDist.length === 0 ? (
                <p className="text-xs text-slate-400">No active members yet.</p>
              ) : (
                <div className="space-y-3">
                  {rolesDist.map((r) => {
                    const pct = Math.round((r.count / totalRoleUsers) * 100);
                    return (
                      <div key={r.role}>
                        <div className="mb-1 flex justify-between text-xs">
                          <span className="font-medium capitalize">{r.role.replace(/_/g, " ")}</span>
                          <span className="font-semibold text-slate-500">{r.count} ({pct}%)</span>
                        </div>
                        <div className="h-2 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                          <div className="h-full rounded-full bg-indigo-500" style={{ width: `${pct}%` }} />
                        </div>
                      </div>
                    );
                  })}
                </div>
              )}
            </div>

            {/* Recent Audit Activity */}
            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Recent Activity</h2>
                <Link href="/settings" className="text-xs font-medium text-brand-600 hover:underline">Audit Log</Link>
              </div>
              {(!data.recent_activities || data.recent_activities.length === 0) ? (
                <p className="text-xs text-slate-400">No recent workspace activity recorded.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.recent_activities.slice(0, 6).map((act) => (
                    <div key={act.id} className="flex items-start justify-between gap-2 border-b border-slate-100 pb-2 text-xs last:border-0 dark:border-slate-800">
                      <div className="min-w-0">
                        <p className="truncate font-mono font-semibold text-slate-700 dark:text-slate-200">{act.action}</p>
                        <p className="truncate text-[11px] text-slate-400">{act.actor_email || "system"} · {act.object_type}</p>
                      </div>
                      <span className="shrink-0 text-[10px] text-slate-400">{new Date(act.at).toLocaleDateString()}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            {/* Workspace Profile & Quick Admin */}
            <div className="card p-5">
              <h2 className="text-sm font-semibold">Quick Administration</h2>
              <dl className="mb-4 mt-3 space-y-1.5 rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800/50">
                <div className="flex justify-between"><dt className="text-slate-500">Country / Currency</dt><dd className="font-semibold">{data.company.country} / {data.company.base_currency}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">TIN</dt><dd className="font-mono">{data.company.tin || "—"}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Trade Licence</dt><dd className="font-mono">{data.company.trade_licence_no || "—"}</dd></div>
              </dl>
              <div className="grid grid-cols-1 gap-2 text-xs">
                <Link href="/company/employees" className="rounded-lg border border-slate-200 px-3 py-2 font-medium hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60">Employees &amp; Invitations →</Link>
                <Link href="/company/roles" className="rounded-lg border border-slate-200 px-3 py-2 font-medium hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60">Dynamic Roles &amp; Permissions →</Link>
                <Link href="/company/branches" className="rounded-lg border border-slate-200 px-3 py-2 font-medium hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60">Branches Management →</Link>
                <Link href="/company/departments" className="rounded-lg border border-slate-200 px-3 py-2 font-medium hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60">Departments Management →</Link>
                <Link href="/company/settings" className="rounded-lg border border-slate-200 px-3 py-2 font-medium hover:bg-slate-50 dark:border-slate-800 dark:hover:bg-slate-800/60">Policies &amp; Numbering →</Link>
              </div>
            </div>
          </div>
        </div>
      ) : null}
    </AppShell>
  );
}
