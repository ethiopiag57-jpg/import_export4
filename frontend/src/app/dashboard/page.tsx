"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  ArrowUpRight,
  Boxes,
  CalendarClock,
  ClipboardCheck,
  FileText,
  Gavel,
  Plus,
  ShieldAlert,
  Ship,
  Wallet,
} from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, StatusBadge } from "@/components/ui";
import { api, ApiError, fmtMoney } from "@/lib/api";
import { useAuth } from "@/lib/auth";

interface DashboardData {
  kpis: Record<string, string | number>;
  shipments_by_status: { status: string; count: number }[];
  lc_deadlines: { id: string; number: string; expiry_date: string; days_left: number }[];
  licence_alerts: { id: string; name: string; partner_type: string; licence_expiry: string; days_left: number }[];
  upcoming_tenders: { id: string; reference: string; title: string; closing_at: string }[];
  recent_orders: { id: string; number: string; buyer: string; currency: string; grand_total: string; status: string; date: string }[];
}

export default function DashboardPage() {
  const { user } = useAuth();
  const [data, setData] = useState<DashboardData | null>(null);
  const [error, setError] = useState("");

  useEffect(() => {
    api
      .getCached<DashboardData>("dashboard", 15000)
      .then(setData)
      .catch((e: ApiError) => setError(e.message || "Failed to load dashboard."));
  }, []);

  const recTotal = Number(data?.kpis.receivables_balance || 0);
  const overdueTotal = Number(data?.kpis.overdue_receivables || 0);
  const overduePct = recTotal > 0 ? Math.min(100, Math.round((overdueTotal / recTotal) * 100)) : 0;
  const maxShip = Math.max(...(data?.shipments_by_status.map((s) => s.count) || [1]), 1);

  return (
    <AppShell>
      {/* Executive Welcome Hero */}
      <div className="mb-6 flex flex-col gap-4 rounded-2xl border border-indigo-200/60 bg-gradient-to-r from-brand-600 via-indigo-600 to-sky-600 p-6 text-white shadow-card sm:flex-row sm:items-center sm:justify-between">
        <div>
          <p className="text-xs font-semibold uppercase tracking-widest text-indigo-100/80">
            {new Date().toLocaleDateString(undefined, { weekday: "long", year: "numeric", month: "long", day: "numeric" })}
          </p>
          <h1 className="mt-1 text-2xl font-bold tracking-tight">
            Welcome back, {user?.name?.split(" ")[0] || "Team"}
          </h1>
          <p className="mt-1 text-sm text-indigo-100/85">
            Real-time snapshot across {user?.company_name || "your company"} trade operations.
          </p>
        </div>
        <div className="flex flex-wrap gap-2">
          <Link href="/sales/quotations" className="inline-flex items-center gap-1.5 rounded-xl bg-white px-4 py-2 text-sm font-semibold text-brand-700 shadow-sm hover:bg-indigo-50 transition">
            <Plus className="h-4 w-4" /> Quotation
          </Link>
          <Link href="/shipments" className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 px-4 py-2 text-sm font-medium text-white ring-1 ring-white/25 hover:bg-white/25 transition">
            <Ship className="h-4 w-4" /> Shipment
          </Link>
          <Link href="/reports" className="inline-flex items-center gap-1.5 rounded-xl bg-white/15 px-4 py-2 text-sm font-medium text-white ring-1 ring-white/25 hover:bg-white/25 transition">
            Reports <ArrowUpRight className="h-3.5 w-3.5" />
          </Link>
        </div>
      </div>

      <Alert message={error} onDismiss={() => setError("")} />
      {!data && !error && <LoadingState />}

      {data && (
        <div className="space-y-6">
          {/* 4 Hero KPIs */}
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2 xl:grid-cols-4">
            {[
              { label: "Active Sales Orders", value: data.kpis.active_orders, sub: `${data.kpis.quotations} quotations open`, icon: FileText, tone: "bg-indigo-50 text-indigo-600 dark:bg-indigo-950/60 dark:text-indigo-400", href: "/sales/orders" },
              { label: "Active Shipments", value: data.kpis.active_shipments, sub: `${data.kpis.active_purchase_orders} active POs`, icon: Ship, tone: "bg-sky-50 text-sky-600 dark:bg-sky-950/60 dark:text-sky-400", href: "/shipments" },
              { label: "Receivables Balance", value: fmtMoney(data.kpis.receivables_balance), sub: `${overduePct}% currently overdue`, icon: Wallet, tone: "bg-emerald-50 text-emerald-600 dark:bg-emerald-950/60 dark:text-emerald-400", href: "/finance" },
              { label: "Overdue Receivables", value: fmtMoney(data.kpis.overdue_receivables), sub: "Requires follow-up", icon: AlertTriangle, tone: overdueTotal > 0 ? "bg-rose-50 text-rose-600 dark:bg-rose-950/60 dark:text-rose-400" : "bg-slate-100 text-slate-500", href: "/finance" },
            ].map(({ label, value, sub, icon: Icon, tone, href }) => (
              <Link key={label} href={href} className="card card-hover group p-5">
                <div className="flex items-start justify-between">
                  <div className={`flex h-11 w-11 items-center justify-center rounded-2xl ${tone}`}>
                    <Icon className="h-5 w-5" />
                  </div>
                  <ArrowUpRight className="h-4 w-4 text-slate-300 transition group-hover:text-brand-600" />
                </div>
                <p className="mt-4 text-xs font-semibold uppercase tracking-wider text-slate-400">{label}</p>
                <p className="mt-1 text-2xl font-bold tracking-tight text-slate-900 tabular-nums dark:text-white">{value}</p>
                <p className="mt-1 text-xs text-slate-500">{sub}</p>
              </Link>
            ))}
          </div>

          {/* 4 Compact Operational Strip Cards */}
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            {[
              { label: "Open Tenders", value: data.kpis.open_tenders, icon: Gavel, href: "/tenders" },
              { label: "Open Tasks", value: data.kpis.open_tasks, icon: ClipboardCheck, href: "/settings" },
              { label: "Products", value: data.kpis.products_count, icon: Boxes, href: "/products" },
              { label: "Partners", value: data.kpis.partners_count, icon: FileText, href: "/partners" },
            ].map(({ label, value, icon: Icon, href }) => (
              <Link key={label} href={href} className="card card-hover flex items-center justify-between px-4 py-3.5">
                <div>
                  <p className="text-xs text-slate-500">{label}</p>
                  <p className="text-xl font-bold text-slate-900 tabular-nums dark:text-white">{value}</p>
                </div>
                <Icon className="h-5 w-5 text-slate-300" />
              </Link>
            ))}
          </div>

          {/* Pipeline Chart + Receivables Bar */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="card p-6 lg:col-span-7">
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h2 className="text-base font-semibold text-slate-900 dark:text-white">Shipment Pipeline</h2>
                  <p className="text-xs text-slate-500">Live distribution by milestone status</p>
                </div>
                <Link href="/shipments" className="inline-flex items-center gap-1 text-xs font-medium text-brand-600 hover:underline">
                  View all <ArrowRight className="h-3 w-3" />
                </Link>
              </div>
              {data.shipments_by_status.length === 0 ? (
                <p className="py-6 text-center text-xs text-slate-400">No shipments recorded yet.</p>
              ) : (
                <div className="space-y-3.5">
                  {data.shipments_by_status.map((s) => (
                    <div key={s.status} className="space-y-1">
                      <div className="flex items-center justify-between text-xs">
                        <span className="font-medium capitalize text-slate-700 dark:text-slate-300">{s.status}</span>
                        <span className="font-semibold tabular-nums text-slate-900 dark:text-white">{s.count}</span>
                      </div>
                      <div className="h-2.5 w-full overflow-hidden rounded-full bg-slate-100 dark:bg-slate-800">
                        <div
                          className="h-full rounded-full bg-gradient-to-r from-brand-500 to-sky-500 transition-all duration-500"
                          style={{ width: `${Math.max(10, Math.round((s.count / maxShip) * 100))}%` }}
                        />
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>

            <div className="card p-6 lg:col-span-5">
              <h2 className="text-base font-semibold text-slate-900 dark:text-white">Receivables Health</h2>
              <p className="text-xs text-slate-500">Outstanding vs overdue balance share</p>
              <div className="mt-6 space-y-4">
                <div className="flex items-end justify-between">
                  <div>
                    <p className="text-xs uppercase tracking-wider text-slate-400">Total Open Balance</p>
                    <p className="mt-1 text-3xl font-bold tabular-nums text-slate-900 dark:text-white">{fmtMoney(recTotal)}</p>
                  </div>
                  <span className={`rounded-full px-2.5 py-1 text-xs font-semibold ${overduePct > 0 ? "bg-rose-50 text-rose-700" : "bg-emerald-50 text-emerald-700"}`}>
                    {overduePct}% overdue
                  </span>
                </div>
                <div className="h-3 w-full overflow-hidden rounded-full bg-emerald-100 dark:bg-emerald-950/60">
                  <div className="h-full rounded-full bg-rose-500 transition-all duration-500" style={{ width: `${overduePct}%` }} />
                </div>
                <div className="grid grid-cols-2 gap-3 pt-1 text-xs">
                  <div className="rounded-xl bg-emerald-50/70 p-3 dark:bg-emerald-950/30">
                    <p className="text-emerald-700 dark:text-emerald-300">Current</p>
                    <p className="mt-0.5 text-sm font-bold tabular-nums text-emerald-900 dark:text-emerald-200">{fmtMoney(Math.max(0, recTotal - overdueTotal))}</p>
                  </div>
                  <div className="rounded-xl bg-rose-50/70 p-3 dark:bg-rose-950/30">
                    <p className="text-rose-700 dark:text-rose-300">Overdue</p>
                    <p className="mt-0.5 text-sm font-bold tabular-nums text-rose-900 dark:text-rose-200">{fmtMoney(overdueTotal)}</p>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Alerts + Recent Orders */}
          <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
            <div className="card overflow-hidden lg:col-span-7">
              <div className="flex items-center justify-between border-b border-slate-100 px-6 py-4 dark:border-slate-800">
                <h2 className="text-base font-semibold text-slate-900 dark:text-white">Recent Sales Orders</h2>
                <Link href="/sales/orders" className="text-xs font-medium text-brand-600 hover:underline">View all</Link>
              </div>
              {data.recent_orders.length === 0 ? (
                <p className="p-8 text-center text-xs text-slate-400">No sales orders yet — convert an approved proforma to get started.</p>
              ) : (
                <div className="table-wrap">
                  <table className="data-table">
                    <thead>
                      <tr><th>Number</th><th>Buyer</th><th>Total</th><th>Status</th></tr>
                    </thead>
                    <tbody>
                      {data.recent_orders.map((o) => (
                        <tr key={o.id}>
                          <td className="font-mono text-xs font-semibold text-brand-700 dark:text-brand-300">{o.number}</td>
                          <td className="font-medium">{o.buyer}</td>
                          <td className="font-semibold">{fmtMoney(o.grand_total, o.currency)}</td>
                          <td><StatusBadge status={o.status} /></td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              )}
            </div>

            <div className="space-y-6 lg:col-span-5">
              <div className="card p-5">
                <div className="mb-3 flex items-center gap-2">
                  <CalendarClock className="h-4 w-4 text-amber-500" />
                  <h2 className="text-sm font-semibold">LC Deadlines (30 Days)</h2>
                </div>
                {data.lc_deadlines.length === 0 ? (
                  <p className="text-xs text-slate-400">No upcoming LC deadlines.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.lc_deadlines.map((lc) => (
                      <li key={lc.id} className="flex items-center justify-between rounded-xl border border-amber-200/70 bg-amber-50/70 px-3.5 py-2.5 text-sm dark:border-amber-900/40 dark:bg-amber-950/30">
                        <span className="font-mono text-xs font-semibold text-amber-900 dark:text-amber-200">{lc.number}</span>
                        <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold text-amber-700 shadow-sm dark:bg-slate-900 dark:text-amber-300">
                          {lc.days_left}d left
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>

              <div className="card p-5">
                <div className="mb-3 flex items-center gap-2">
                  <ShieldAlert className="h-4 w-4 text-rose-500" />
                  <h2 className="text-sm font-semibold">Partner Licence Alerts (60 Days)</h2>
                </div>
                {data.licence_alerts.length === 0 ? (
                  <p className="text-xs text-slate-400">All partner licences are current.</p>
                ) : (
                  <ul className="space-y-2">
                    {data.licence_alerts.map((a) => (
                      <li key={a.id} className="flex items-center justify-between rounded-xl border border-rose-200/70 bg-rose-50/70 px-3.5 py-2.5 text-sm dark:border-rose-900/40 dark:bg-rose-950/30">
                        <div>
                          <p className="text-xs font-semibold text-rose-900 dark:text-rose-200">{a.name}</p>
                          <p className="text-[10px] uppercase text-rose-600/80">{a.partner_type} · Exp {a.licence_expiry}</p>
                        </div>
                        <span className="rounded-full bg-white px-2 py-0.5 text-[11px] font-semibold text-rose-700 shadow-sm dark:bg-slate-900 dark:text-rose-300">
                          {a.days_left}d
                        </span>
                      </li>
                    ))}
                  </ul>
                )}
              </div>
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
