"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface HealthData {
  database: string;
  outbox_pending: number;
  outbox_failed: number;
  outbox_processed: number;
  failed_jobs: { id: string; event_type: string; attempts: number; last_error: string; created_at: string }[];
}

export default function PlatformSystemHealthPage() {
  const [data, setData] = useState<HealthData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () => {
    setLoading(true);
    api
      .get<HealthData>("platform/system-health")
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const retryFailed = async () => {
    setError("");
    try {
      const res = await api.post<{ retried: number }>("platform/retry-failed-jobs");
      setSuccess(`Re-queued ${res.retried} failed job(s).`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader
        title="System Health"
        subtitle="Database connectivity and background outbox job monitoring"
        actions={
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={load}>Refresh</button>
            {data && data.outbox_failed > 0 && (
              <button className="btn-primary" onClick={retryFailed}>Retry Failed Jobs</button>
            )}
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />
      {loading ? <LoadingState /> : data ? (
        <div className="space-y-6">
          <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
            <div className="card p-5"><p className="text-xs text-slate-500">Database</p><div className="mt-2"><StatusBadge status={data.database === "ok" ? "active" : "cancelled"} /></div></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Pending Jobs</p><p className="mt-1 text-2xl font-bold">{data.outbox_pending}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Processed Jobs</p><p className="mt-1 text-2xl font-bold">{data.outbox_processed}</p></div>
            <div className="card p-5"><p className="text-xs text-slate-500">Failed Jobs</p><p className="mt-1 text-2xl font-bold text-rose-600">{data.outbox_failed}</p></div>
          </div>

          {data.failed_jobs.length === 0 ? <EmptyState title="No failed background jobs" /> : (
            <div className="card table-wrap">
              <table className="data-table">
                <thead><tr><th>Event</th><th>Attempts</th><th>Last Error</th><th>Created</th></tr></thead>
                <tbody>
                  {data.failed_jobs.map((j) => (
                    <tr key={j.id}>
                      <td className="font-mono text-xs">{j.event_type}</td>
                      <td>{j.attempts}</td>
                      <td className="text-xs text-rose-600">{j.last_error}</td>
                      <td className="text-xs">{new Date(j.created_at).toLocaleString()}</td>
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
