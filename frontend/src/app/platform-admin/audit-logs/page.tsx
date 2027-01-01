"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, PageHeader } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface AuditRow {
  id: string;
  actor_email: string | null;
  action: string;
  object_type: string;
  object_id: string;
  request_id: string;
  at: string;
}

export default function PlatformAuditLogsPage() {
  const [rows, setRows] = useState<AuditRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [search, setSearch] = useState("");

  useEffect(() => {
    api
      .get<PagedResponse<AuditRow>>("platform/audit-logs")
      .then((d) => setRows(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const filtered = rows.filter((a) => {
    const q = search.trim().toLowerCase();
    return !q || a.action.toLowerCase().includes(q) || (a.actor_email || "").toLowerCase().includes(q) || a.object_type.toLowerCase().includes(q);
  });

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Platform Audit Logs"
        subtitle="Immutable cross-company audit trail for platform administration"
        actions={<a href="/api/v1/platform/audit-logs/export-csv" className="btn-secondary">Export CSV</a>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <div className="mb-4">
        <input className="input max-w-sm" placeholder="Filter by action, actor, or object..." value={search} onChange={(e) => setSearch(e.target.value)} />
      </div>
      {loading ? <LoadingState /> : filtered.length === 0 ? <EmptyState title="No audit logs found" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Object</th><th>Request ID</th></tr></thead>
            <tbody>
              {filtered.map((a) => (
                <tr key={a.id}>
                  <td className="text-xs">{new Date(a.at).toLocaleString()}</td>
                  <td>{a.actor_email || "system"}</td>
                  <td className="font-mono text-xs">{a.action}</td>
                  <td className="text-xs">{a.object_type} ({a.object_id.slice(0, 8)}…)</td>
                  <td className="font-mono text-[11px] text-slate-400">{a.request_id || "—"}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PlatformAdminShell>
  );
}
