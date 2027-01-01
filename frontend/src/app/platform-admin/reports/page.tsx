"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, PageHeader, Tabs } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface ReportData {
  name: string;
  headers: string[];
  rows: (string | number)[][];
}

export default function PlatformReportsPage() {
  const [name, setName] = useState<"companies" | "registrations" | "subscriptions" | "users" | "storage">("companies");
  const [data, setData] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    api
      .get<ReportData>(`platform/reports/${name}`)
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, [name]);

  return (
    <PlatformAdminShell>
      <PageHeader
        title="Platform Reports"
        subtitle="Cross-tenant operational, subscription, user, and storage reports"
        actions={
          <div className="flex gap-2">
            <a href={`/api/v1/platform/reports/${name}?export=csv`} className="btn-secondary">Export CSV</a>
            <a href={`/api/v1/platform/reports/${name}?export=xlsx`} className="btn-primary">Export Excel</a>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Tabs
        items={[
          { key: "companies", label: "Companies" },
          { key: "registrations", label: "Registrations" },
          { key: "subscriptions", label: "Subscriptions" },
          { key: "users", label: "Users" },
          { key: "storage", label: "Storage" },
        ]}
        active={name}
        onChange={setName}
      />

      {loading ? <LoadingState /> : !data || data.rows.length === 0 ? <EmptyState title="No report rows" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr>{data.headers.map((h) => <th key={h}>{h}</th>)}</tr></thead>
            <tbody>
              {data.rows.map((r, idx) => (
                <tr key={idx}>{r.map((cell, ci) => <td key={ci} className="text-xs">{String(cell)}</td>)}</tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </PlatformAdminShell>
  );
}
