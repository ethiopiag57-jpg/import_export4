"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface SecurityData {
  active_sessions: number;
  total_active_users: number;
  two_factor_enabled_users: number;
  super_admins: { id: string; email: string; name: string; last_login: string | null }[];
  recent_security_events: { id: string; actor_email: string; company_name: string; action: string; request_id: string; at: string }[];
}

export default function PlatformSecurityPage() {
  const [data, setData] = useState<SecurityData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () => {
    setLoading(true);
    api
      .get<SecurityData>("platform/security")
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const revoke = async (userId: string) => {
    setError("");
    try {
      const res = await api.post<{ detail: string }>("platform/security/revoke-sessions", { user_id: userId });
      setSuccess(res.detail);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader title="Security Center" subtitle="Active sessions, 2FA adoption, Super Admin accounts, and login security events" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-3">
            <div className="card p-5"><p className="text-xs text-slate-500">Active Sessions</p><p className="mt-1 text-2xl font-bold">{data.active_sessions}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Active Users</p><p className="mt-1 text-2xl font-bold">{data.total_active_users}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">2FA Enabled</p><p className="mt-1 text-2xl font-bold text-emerald-600">{data.two_factor_enabled_users}</p></div>
          </div>

          <div className="card table-wrap">
            <div className="border-b border-slate-100 px-5 py-3 dark:border-slate-800"><h2 className="text-sm font-semibold">Platform Super Admins</h2></div>
            <table className="data-table">
              <thead><tr><th>Name</th><th>Email</th><th>Last Login</th><th className="text-right">Action</th></tr></thead>
              <tbody>
                {data.super_admins.map((u) => (
                  <tr key={u.id}>
                    <td className="font-semibold">{u.name}</td>
                    <td className="text-xs">{u.email}</td>
                    <td className="text-xs text-slate-500">{u.last_login ? new Date(u.last_login).toLocaleString() : "—"}</td>
                    <td className="text-right"><button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => revoke(u.id)}>Revoke Sessions</button></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>

          {data.recent_security_events.length === 0 ? <EmptyState title="No recent security events" /> : (
            <div className="card table-wrap">
              <div className="border-b border-slate-100 px-5 py-3 dark:border-slate-800"><h2 className="text-sm font-semibold">Recent Authentication Events</h2></div>
              <table className="data-table">
                <thead><tr><th>When</th><th>User</th><th>Workspace</th><th>Event</th></tr></thead>
                <tbody>
                  {data.recent_security_events.map((e) => (
                    <tr key={e.id}>
                      <td className="text-xs">{new Date(e.at).toLocaleString()}</td>
                      <td className="text-xs">{e.actor_email}</td>
                      <td className="text-xs">{e.company_name}</td>
                      <td><StatusBadge status={e.action.split(".").pop() || e.action} /></td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      ) : null}
    </PlatformAdminShell>
  );
}
