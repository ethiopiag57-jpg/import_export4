"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface PlatformDashboard {
  total_companies: number;
  active_companies: number;
  suspended_companies: number;
  pending_registrations: number;
  info_requested_registrations: number;
  rejected_registrations: number;
  total_users: number;
  total_employees: number;
  total_branches: number;
  active_subscriptions: number;
  monthly_revenue: string;
  open_support_tickets: number;
  active_modules: number;
  total_storage_bytes: number;
  failed_background_jobs: number;
  pending_background_jobs: number;
  system_health: string;
  subscription_breakdown: { id: string; code: string; name: string; active_subscriptions: number }[];
  recent_activities: { id: string; company_name: string | null; actor_email: string; action: string; object_type: string; at: string }[];
}

export default function PlatformAdminDashboardPage() {
  const [data, setData] = useState<PlatformDashboard | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .get<PlatformDashboard>("platform/dashboard")
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const formatBytes = (bytes: number) => {
    if (!bytes) return "0 MB";
    return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
  };

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Platform Administration"
        subtitle="Multi-company SaaS overview, registrations, subscriptions, storage, and system health"
        badge={data ? data.system_health.toUpperCase() : undefined}
        actions={
          <>
            <Link href="/platform-admin/registrations" className="btn-secondary">Review Registrations</Link>
            <Link href="/platform-admin/companies" className="btn-primary">Manage Companies</Link>
          </>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      {loading ? (
        <LoadingState />
      ) : data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="card p-5"><p className="text-xs text-slate-500">Total Companies</p><p className="mt-1 text-2xl font-bold">{data.total_companies}</p><p className="mt-1 text-xs text-emerald-600">{data.active_companies} active · {data.suspended_companies} suspended</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Pending Applications</p><p className="mt-1 text-2xl font-bold">{data.pending_registrations}</p><p className="mt-1 text-xs text-slate-500">{data.info_requested_registrations} info req · {data.rejected_registrations} rejected</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Total Users / Employees</p><p className="mt-1 text-2xl font-bold">{data.total_users ?? data.total_employees}</p><p className="mt-1 text-xs text-slate-500">{data.total_branches} branches</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Active Subscriptions</p><p className="mt-1 text-2xl font-bold">{data.active_subscriptions ?? 0}</p><p className="mt-1 text-xs text-indigo-600">Monthly Rev: ${data.monthly_revenue ?? "0.00"}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Storage Used</p><p className="mt-1 text-2xl font-bold">{formatBytes(data.total_storage_bytes)}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Background Jobs</p><p className="mt-1 text-2xl font-bold">{data.failed_background_jobs} failed</p><p className="mt-1 text-xs text-slate-500">{data.pending_background_jobs} pending</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Open Support Tickets</p><p className="mt-1 text-2xl font-bold">{data.open_support_tickets ?? 0}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Active Modules</p><p className="mt-1 text-2xl font-bold">{data.active_modules ?? 0}</p></div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Subscription Plans</h2>
                <Link href="/platform-admin/subscriptions" className="text-xs font-medium text-brand-600 hover:underline">Manage</Link>
              </div>
              {data.subscription_breakdown.length === 0 ? (
                <p className="text-xs text-slate-400">No subscription plans created yet.</p>
              ) : (
                <div className="space-y-2.5">
                  {data.subscription_breakdown.map((p) => (
                    <div key={p.id} className="flex items-center justify-between rounded-lg bg-slate-50 px-3 py-2 text-sm dark:bg-slate-800/60">
                      <span className="font-medium">{p.name}</span>
                      <span className="text-xs font-semibold text-brand-600">{p.active_subscriptions} active</span>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card p-5 lg:col-span-2">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-sm font-semibold">Recent Platform Activity</h2>
                <Link href="/platform-admin/audit-logs" className="text-xs font-medium text-brand-600 hover:underline">View Audit Log</Link>
              </div>
              {data.recent_activities.length === 0 ? (
                <p className="text-xs text-slate-400">No recent activity recorded.</p>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead><tr><th>Time</th><th>Company</th><th>Actor</th><th>Action</th></tr></thead>
                    <tbody>
                      {data.recent_activities.map((a) => (
                        <tr key={a.id}>
                          <td className="text-xs">{new Date(a.at).toLocaleString()}</td>
                          <td className="font-medium">{a.company_name || "Platform"}</td>
                          <td className="text-xs">{a.actor_email}</td>
                          <td><StatusBadge status={a.action.split(".").pop() || a.action} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>
          </div>
        </div>
      ) : null}
    </PlatformAdminShell>
  );
}
