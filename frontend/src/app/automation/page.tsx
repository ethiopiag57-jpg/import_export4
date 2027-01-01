"use client";
import React, { useEffect, useState } from "react";
import { CheckCircle2, Play, RefreshCw, Zap } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface AutoSummary { pending_events: number; failed_events: number; processed_events: number; }
interface TaskItem { id: string; title: string; object_type: string; owner_email: string | null; due_date: string | null; status: string; }
interface AutoRule { id: string; name: string; trigger_event: string; action_type: string; is_enabled: boolean; requires_human_approval: boolean; version: number; }
interface AutoRun { id: string; rule_name: string; event_key: string; status: string; error: string; created_at: string; }

export default function AutomationPage() {
  const [tab, setTab] = useState<"tasks" | "rules" | "runs">("tasks");
  const [summary, setSummary] = useState<AutoSummary | null>(null);
  const [tasks, setTasks] = useState<TaskItem[]>([]);
  const [rules, setRules] = useState<AutoRule[]>([]);
  const [runs, setRuns] = useState<AutoRun[]>([]);
  const [loading, setLoading] = useState(true);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<AutoSummary>("automation-runs/summary"),
      api.get<PagedResponse<TaskItem>>("tasks"),
      api.get<PagedResponse<AutoRule>>("automation-rules").catch(() => ({ results: [] } as unknown as PagedResponse<AutoRule>)),
      api.get<PagedResponse<AutoRun>>("automation-runs"),
    ])
      .then(([s, t, r, rn]) => {
        setSummary(s);
        setTasks(unwrapList(t));
        setRules(unwrapList(r));
        setRuns(unwrapList(rn));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const processNow = async () => {
    setRunning(true);
    setError("");
    try {
      const res = await api.post<{ processed: number }>("automation-runs/process");
      setSuccess(`Processed ${res.processed} outbox event(s) safely.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setRunning(false);
    }
  };

  const toggleRule = async (r: AutoRule) => {
    try {
      await api.patch(`automation-rules/${r.id}`, { is_enabled: !r.is_enabled, version: r.version });
      setSuccess(`Rule '${r.name}' ${!r.is_enabled ? "enabled" : "disabled"}.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Trade Automation & Tasks"
        subtitle="Human-supervised event outbox, automatic order checklists, draft journals, and rule switches"
        actions={
          <button className="btn-primary" disabled={running} onClick={processNow}>
            <Play className="h-4 w-4" /> {running ? "Processing..." : "Run Pending Automations"}
          </button>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {summary && (
        <div className="mb-6 grid grid-cols-1 gap-4 sm:grid-cols-3">
          <div className="card p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Pending Outbox Events</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-brand-600">{summary.pending_events}</p>
          </div>
          <div className="card p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Processed Events</p>
            <p className="mt-1 text-2xl font-bold tabular-nums text-emerald-600">{summary.processed_events}</p>
          </div>
          <div className="card p-4">
            <p className="text-xs font-semibold uppercase tracking-wider text-slate-400">Failed Events</p>
            <p className={`mt-1 text-2xl font-bold tabular-nums ${summary.failed_events > 0 ? "text-rose-600" : "text-slate-700 dark:text-slate-200"}`}>{summary.failed_events}</p>
          </div>
        </div>
      )}

      <Tabs
        items={[
          { key: "tasks", label: "Checklists & Tasks", count: tasks.length },
          { key: "rules", label: "Automation Rules", count: rules.length },
          { key: "runs", label: "Execution Log", count: runs.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? <LoadingState /> : tab === "tasks" ? (
        tasks.length === 0 ? <EmptyState title="No tasks queued" icon={<Zap className="h-5 w-5" />} /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Task</th><th>Module</th><th>Owner</th><th>Due Date</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {tasks.map((t) => (
                    <tr key={t.id}>
                      <td className="font-medium">{t.title}</td>
                      <td className="text-xs capitalize text-slate-500">{(t.object_type || "general").replace(/_/g, " ")}</td>
                      <td className="text-xs">{t.owner_email || "Unassigned"}</td>
                      <td className="text-xs">{t.due_date || "—"}</td>
                      <td><StatusBadge status={t.status} /></td>
                      <td className="text-right">
                        {t.status !== "done" && (
                          <button
                            className="inline-flex items-center gap-1 text-xs font-semibold text-emerald-600 hover:underline"
                            onClick={async () => {
                              await api.post(`tasks/${t.id}/complete`);
                              setSuccess("Task marked complete.");
                              load();
                            }}
                          >
                            <CheckCircle2 className="h-3.5 w-3.5" /> Complete
                          </button>
                        )}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "rules" ? (
        rules.length === 0 ? <EmptyState title="No automation rules visible for your role" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Rule</th><th>Trigger Event</th><th>Human Review</th><th>Status</th><th className="text-right">Toggle</th></tr></thead>
                <tbody>
                  {rules.map((r) => (
                    <tr key={r.id}>
                      <td className="font-medium">{r.name}</td>
                      <td className="font-mono text-xs">{r.trigger_event}</td>
                      <td className="text-xs">{r.requires_human_approval ? "Required (Draft/Task)" : "Auto"}</td>
                      <td><StatusBadge status={r.is_enabled ? "approved" : "closed"} /></td>
                      <td className="text-right">
                        <button className="btn-secondary py-1 text-xs" onClick={() => toggleRule(r)}>
                          {r.is_enabled ? "Turn Off" : "Turn On"}
                        </button>
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : runs.length === 0 ? (
        <EmptyState title="No automation runs yet" description="Click 'Run Pending Automations' to process queued trade events." />
      ) : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Rule</th><th>Event Key</th><th>Status</th><th>Error</th><th className="text-right">Action</th></tr></thead>
              <tbody>
                {runs.map((rn) => (
                  <tr key={rn.id}>
                    <td className="font-medium">{rn.rule_name}</td>
                    <td className="font-mono text-xs">{rn.event_key}</td>
                    <td><StatusBadge status={rn.status} /></td>
                    <td className="text-xs text-rose-600">{rn.error || "—"}</td>
                    <td className="text-right">
                      {rn.status === "failed" && (
                        <button
                          className="inline-flex items-center gap-1 text-xs font-semibold text-brand-600 hover:underline"
                          onClick={async () => {
                            await api.post(`automation-runs/${rn.id}/retry`);
                            setSuccess("Automation run retried.");
                            load();
                          }}
                        >
                          <RefreshCw className="h-3.5 w-3.5" /> Retry
                        </button>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}
    </AppShell>
  );
}
