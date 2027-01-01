"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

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
    email?: string;
    phone?: string;
  };
  employees_count: number;
  branches_count: number;
  departments_count: number;
  warehouses_count: number;
  documents_count: number;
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

  return (
    <AppShell>
      <PageHeader
        title={data?.company.name || "Company Workspace"}
        subtitle="Company overview, employees, dynamic roles, branches, departments, and subscription limits"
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
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-5">
            <div className="card p-5">
              <p className="text-xs text-slate-500">Employees</p>
              <p className="mt-1 text-2xl font-bold">{data.employees_count}</p>
              <UsageBar used={data.employees_count} limit={data.subscription?.max_employees ?? null} />
            </div>
            <div className="card p-5">
              <p className="text-xs text-slate-500">Branches</p>
              <p className="mt-1 text-2xl font-bold">{data.branches_count}</p>
              <UsageBar used={data.branches_count} limit={data.subscription?.max_branches ?? null} />
            </div>
            <div className="card p-5"><p className="text-xs text-slate-500">Departments</p><p className="mt-1 text-2xl font-bold">{data.departments_count}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Warehouses</p><p className="mt-1 text-2xl font-bold">{data.warehouses_count}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Documents</p><p className="mt-1 text-2xl font-bold">{data.documents_count}</p></div>
          </div>

          <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
            <div className="card p-5">
              <h2 className="text-sm font-semibold">Workspace Profile</h2>
              <dl className="mt-3 space-y-2 text-sm">
                <div className="flex justify-between"><dt className="text-slate-500">Country</dt><dd className="font-medium">{data.company.country}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Base Currency</dt><dd className="font-medium">{data.company.base_currency}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Business Type</dt><dd className="font-medium">{data.company.business_type || "import_export"}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">TIN</dt><dd className="font-mono text-xs">{data.company.tin || "—"}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Reg. No.</dt><dd className="font-mono text-xs">{data.company.registration_no || "—"}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Trade Licence</dt><dd className="font-mono text-xs">{data.company.trade_licence_no || "—"}</dd></div>
              </dl>
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-semibold">Subscription &amp; Plan</h2>
              {data.subscription ? (
                <dl className="mt-3 space-y-2 text-sm">
                  <div className="flex justify-between"><dt className="text-slate-500">Plan</dt><dd className="font-semibold text-brand-600">{data.subscription.plan_name}</dd></div>
                  <div className="flex justify-between"><dt className="text-slate-500">Status</dt><dd><StatusBadge status={data.subscription.status} /></dd></div>
                  <div className="flex justify-between"><dt className="text-slate-500">Employee Limit</dt><dd>{data.subscription.max_employees ?? "Unlimited"}</dd></div>
                  <div className="flex justify-between"><dt className="text-slate-500">Branch Limit</dt><dd>{data.subscription.max_branches ?? "Unlimited"}</dd></div>
                </dl>
              ) : (
                <p className="mt-3 text-xs text-slate-400">No subscription limit attached (default workspace).</p>
              )}
            </div>

            <div className="card p-5">
              <h2 className="text-sm font-semibold">Quick Administration</h2>
              <div className="mt-3 grid grid-cols-1 gap-2 text-xs">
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
