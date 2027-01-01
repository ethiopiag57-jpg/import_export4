"use client";
import React, { useEffect, useState } from "react";
import { Download } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

const REPORTS = [
  { key: "sales-summary", label: "Sales Summary" },
  { key: "export-by-buyer", label: "Exports by Buyer" },
  { key: "import-summary", label: "Import Purchase Summary" },
  { key: "stock-valuation", label: "Stock Valuation" },
  { key: "receivables-ageing", label: "Receivables Ageing" },
  { key: "trial-balance", label: "Trial Balance" },
];

interface ReportData {
  name: string;
  headers: string[];
  rows: (string | number)[][];
  count: number;
}

export default function ReportsPage() {
  const [selected, setSelected] = useState("sales-summary");
  const [data, setData] = useState<ReportData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  useEffect(() => {
    setLoading(true);
    setError("");
    api
      .get<ReportData>(`reports/${selected}`)
      .then(setData)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, [selected]);

  return (
    <AppShell>
      <PageHeader
        title="Reports & Export"
        subtitle="Operational and financial reports with CSV and Excel download"
        actions={
          <div className="flex gap-2">
            <a className="btn-secondary" href={`/api/v1/reports/${selected}?export=csv`}><Download className="h-4 w-4" /> CSV</a>
            <a className="btn-secondary" href={`/api/v1/reports/${selected}?export=xlsx`}><Download className="h-4 w-4" /> Excel</a>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />

      <div className="mb-4 flex flex-wrap gap-2">
        {REPORTS.map((r) => (
          <button key={r.key} onClick={() => setSelected(r.key)} className={selected === r.key ? "btn-primary" : "btn-secondary"}>
            {r.label}
          </button>
        ))}
      </div>

      {loading ? (
        <LoadingState />
      ) : !data || data.rows.length === 0 ? (
        <EmptyState title="No data for this report yet" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr>{data.headers.map((h) => <th key={h}>{h}</th>)}</tr>
            </thead>
            <tbody>
              {data.rows.map((row, idx) => (
                <tr key={idx}>
                  {row.map((cell, cidx) => <td key={cidx}>{cell}</td>)}
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
