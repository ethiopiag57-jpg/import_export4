"use client";
import React, { useEffect, useMemo, useState } from "react";
import { Plus, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface Account { id: string; code: string; name: string; account_type: string; currency: string; }
interface Period { id: string; name: string; status: string; }
interface Journal { id: string; number: string; entry_date: string; period_name: string; memo: string; status: string; total_debit: string; total_credit: string; }
interface TrialBalance { rows: { code: string; name: string; account_type: string; debit: string; credit: string; balance: string }[]; total_debit: string; total_credit: string; balanced: boolean; }

export default function AccountingPage() {
  const [tab, setTab] = useState<"trial" | "journals" | "accounts">("trial");
  const [tb, setTb] = useState<TrialBalance | null>(null);
  const [journals, setJournals] = useState<Journal[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [periods, setPeriods] = useState<Period[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [jeOpen, setJeOpen] = useState(false);
  const [entryDate, setEntryDate] = useState(() => new Date().toISOString().slice(0, 10));
  const [periodId, setPeriodId] = useState("");
  const [memo, setMemo] = useState("");
  const [jeLines, setJeLines] = useState([
    { account: "", debit_local: "0.00", credit_local: "0.00", description: "" },
    { account: "", debit_local: "0.00", credit_local: "0.00", description: "" },
  ]);

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<TrialBalance>("journals/trial-balance"),
      api.get<PagedResponse<Journal>>("journals"),
      api.get<PagedResponse<Account>>("accounts?page_size=100"),
      api.get<PagedResponse<Period>>("periods"),
    ])
      .then(([t, j, a, p]) => {
        setTb(t);
        setJournals(unwrapList(j));
        setAccounts(unwrapList(a));
        setPeriods(unwrapList(p));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const totalDebit = useMemo(() => jeLines.reduce((s, l) => s + (Number(l.debit_local) || 0), 0), [jeLines]);
  const totalCredit = useMemo(() => jeLines.reduce((s, l) => s + (Number(l.credit_local) || 0), 0), [jeLines]);
  const balanced = totalDebit > 0 && Math.abs(totalDebit - totalCredit) < 0.005;

  const act = async (path: string, msg: string) => {
    try {
      await api.post(path);
      setSuccess(msg);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const createJe = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("journals", { entry_date: entryDate, period: periodId, memo, lines: jeLines.filter((l) => l.account) });
      setJeOpen(false);
      setMemo("");
      setSuccess("Journal entry created as draft.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Accounting & Costing"
        subtitle="Chart of accounts, balanced journal entries, period controls, and trial balance"
        actions={
          <div className="flex gap-2">
            <button className="btn-secondary" onClick={() => act("accounts/seed-template", "Default chart of accounts seeded.")}>Seed Default CoA</button>
            <button className="btn-primary" onClick={() => { setJeOpen(true); if (!periodId && periods[0]) setPeriodId(periods[0].id); }}>
              <Plus className="h-4 w-4" /> New Journal
            </button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "trial", label: "Trial Balance", count: tb?.rows.length || 0 },
          { key: "journals", label: "Journal Entries", count: journals.length },
          { key: "accounts", label: "Chart of Accounts", count: accounts.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? (
        <LoadingState />
      ) : tab === "trial" ? (
        !tb || tb.rows.length === 0 ? (
          <EmptyState title="No posted journal entries yet" description="Create and post a balanced journal entry to populate the trial balance." />
        ) : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Code</th><th>Account</th><th>Type</th><th className="text-right">Debit</th><th className="text-right">Credit</th><th className="text-right">Balance</th></tr></thead>
                <tbody>
                  {tb.rows.map((r) => (
                    <tr key={r.code}>
                      <td className="font-mono text-xs font-semibold">{r.code}</td>
                      <td className="font-medium">{r.name}</td>
                      <td className="capitalize text-xs text-slate-500">{r.account_type.replace(/_/g, " ")}</td>
                      <td className="text-right">{fmtMoney(r.debit)}</td>
                      <td className="text-right">{fmtMoney(r.credit)}</td>
                      <td className="text-right font-semibold">{fmtMoney(r.balance)}</td>
                    </tr>
                  ))}
                  <tr className="bg-slate-50 font-bold dark:bg-slate-800/80">
                    <td colSpan={3}>Totals ({tb.balanced ? "Balanced" : "OUT OF BALANCE"})</td>
                    <td className="text-right">{fmtMoney(tb.total_debit)}</td>
                    <td className="text-right">{fmtMoney(tb.total_credit)}</td>
                    <td className="text-right">—</td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : tab === "journals" ? (
        journals.length === 0 ? <EmptyState title="No journal entries yet" /> : (
          <div className="card overflow-hidden">
            <div className="table-wrap">
              <table className="data-table">
                <thead><tr><th>Number</th><th>Date</th><th>Period</th><th>Memo</th><th className="text-right">Debit / Credit</th><th>Status</th><th className="text-right">Action</th></tr></thead>
                <tbody>
                  {journals.map((j) => (
                    <tr key={j.id}>
                      <td className="font-mono text-xs font-semibold">{j.number}</td>
                      <td className="text-xs text-slate-500">{j.entry_date}</td>
                      <td>{j.period_name}</td>
                      <td>{j.memo || "—"}</td>
                      <td className="text-right text-xs font-medium">{fmtMoney(j.total_debit)} / {fmtMoney(j.total_credit)}</td>
                      <td><StatusBadge status={j.status} /></td>
                      <td className="space-x-2 text-right text-xs">
                        {j.status === "draft" && <button className="font-semibold text-emerald-600 hover:underline" onClick={() => act(`journals/${j.id}/post`, "Journal posted.")}>Post</button>}
                        {j.status === "posted" && <button className="font-semibold text-orange-600 hover:underline" onClick={() => act(`journals/${j.id}/reverse`, "Reversal entry posted.")}>Reverse</button>}
                      </td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          </div>
        )
      ) : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead><tr><th>Code</th><th>Name</th><th>Type</th><th>Currency</th></tr></thead>
              <tbody>
                {accounts.map((a) => (
                  <tr key={a.id}>
                    <td className="font-mono text-xs font-semibold">{a.code}</td>
                    <td className="font-medium">{a.name}</td>
                    <td className="capitalize text-xs text-slate-500">{a.account_type.replace(/_/g, " ")}</td>
                    <td>{a.currency}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <Modal open={jeOpen} title="New Journal Entry" subtitle="Entry must balance (Debit = Credit > 0) before posting." onClose={() => setJeOpen(false)} wide>
        <form onSubmit={createJe} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div><label className="label">Date</label><input className="input" type="date" required value={entryDate} onChange={(e) => setEntryDate(e.target.value)} /></div>
            <div>
              <label className="label">Fiscal Period</label>
              <select className="input" required value={periodId} onChange={(e) => setPeriodId(e.target.value)}>
                <option value="">Select period...</option>
                {periods.map((p) => <option key={p.id} value={p.id}>{p.name} ({p.status})</option>)}
              </select>
            </div>
            <div><label className="label">Memo</label><input className="input" value={memo} onChange={(e) => setMemo(e.target.value)} placeholder="Description" /></div>
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="label mb-0">Lines</label>
              <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setJeLines([...jeLines, { account: "", debit_local: "0.00", credit_local: "0.00", description: "" }])}>+ Add line</button>
            </div>
            {jeLines.map((l, idx) => (
              <div key={idx} className="grid grid-cols-12 items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/50 p-2 dark:border-slate-800 dark:bg-slate-800/30">
                <select className="input col-span-5" required value={l.account} onChange={(e) => { const n = [...jeLines]; n[idx] = { ...l, account: e.target.value }; setJeLines(n); }}>
                  <option value="">Account...</option>
                  {accounts.map((a) => <option key={a.id} value={a.id}>{a.code} — {a.name}</option>)}
                </select>
                <input className="input col-span-3" type="number" step="0.01" placeholder="Debit" value={l.debit_local} onChange={(e) => { const n = [...jeLines]; n[idx] = { ...l, debit_local: e.target.value }; setJeLines(n); }} />
                <input className="input col-span-3" type="number" step="0.01" placeholder="Credit" value={l.credit_local} onChange={(e) => { const n = [...jeLines]; n[idx] = { ...l, credit_local: e.target.value }; setJeLines(n); }} />
                <button type="button" className="col-span-1 flex justify-center text-slate-400 hover:text-rose-600" onClick={() => setJeLines(jeLines.filter((_, i) => i !== idx))}><Trash2 className="h-4 w-4" /></button>
              </div>
            ))}
          </div>
          <div className="flex items-center justify-between rounded-xl bg-slate-50 p-3.5 text-sm dark:bg-slate-800/50">
            <div>
              <span className="text-slate-500">Debit: <strong>{fmtMoney(totalDebit)}</strong> · Credit: <strong>{fmtMoney(totalCredit)}</strong></span>
              <span className={`ml-3 rounded-full px-2 py-0.5 text-xs font-semibold ${balanced ? "bg-emerald-100 text-emerald-700" : "bg-amber-100 text-amber-700"}`}>
                {balanced ? "Balanced" : "Unbalanced"}
              </span>
            </div>
            <div className="flex gap-2"><button type="button" className="btn-secondary" onClick={() => setJeOpen(false)}>Cancel</button><button type="submit" className="btn-primary">Save Draft</button></div>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
