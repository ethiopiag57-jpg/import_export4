"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, PageHeader, Tabs } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface Company {
  name: string;
  country: string;
  base_currency: string;
  address: string;
  tin: string;
  bin: string;
  erc_no: string;
  irc_no: string;
  nbe_account_no: string;
  po_approval_limit: string;
  version: number;
}
interface AuditRow { id: string; actor_email: string | null; action: string; object_type: string; object_id: string; at: string; }
interface CountryRule { id: string; country_code: string; rule_type: string; name: string; rate: string | null; start_date: string; source_document: string; }
interface AutoRule { id: string; name: string; trigger_event: string; is_enabled: boolean; requires_human_approval: boolean; version: number; }

export default function SettingsPage() {
  const [tab, setTab] = useState<"company" | "rules" | "automation" | "audit">("company");
  const [company, setCompany] = useState<Company | null>(null);
  const [rules, setRules] = useState<CountryRule[]>([]);
  const [autos, setAutos] = useState<AutoRule[]>([]);
  const [audits, setAudits] = useState<AuditRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    setLoading(true);
    Promise.all([
      api.get<Company>("company"),
      api.get<PagedResponse<CountryRule>>("country-rules").catch(() => ({ results: [] } as unknown as PagedResponse<CountryRule>)),
      api.get<PagedResponse<AutoRule>>("automation-rules").catch(() => ({ results: [] } as unknown as PagedResponse<AutoRule>)),
      api.get<PagedResponse<AuditRow>>("audit-logs").catch(() => ({ results: [] } as unknown as PagedResponse<AuditRow>)),
    ])
      .then(([c, r, a, au]) => {
        setCompany(c);
        setRules(unwrapList(r));
        setAutos(unwrapList(a));
        setAudits(unwrapList(au));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const saveCompany = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!company) return;
    setError("");
    try {
      const updated = await api.patch<Company>("company", company);
      setCompany(updated);
      setSuccess("Company settings saved.");
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader title="Settings & Governance" subtitle="Company profile, licences, dated country rules, automation switches, and immutable audit log" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "company", label: "Company" },
          { key: "rules", label: "Country Rules", count: rules.length },
          { key: "automation", label: "Automation", count: autos.length },
          { key: "audit", label: "Audit Log", count: audits.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {loading ? <LoadingState /> : tab === "company" && company ? (
        <form onSubmit={saveCompany} className="card max-w-2xl space-y-4 p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div><label className="label">Company Name</label><input className="input" value={company.name} onChange={(e) => setCompany({ ...company, name: e.target.value })} /></div>
            <div><label className="label">Base Currency</label><input className="input" maxLength={3} value={company.base_currency} onChange={(e) => setCompany({ ...company, base_currency: e.target.value.toUpperCase() })} /></div>
            <div><label className="label">TIN (ET)</label><input className="input" value={company.tin} onChange={(e) => setCompany({ ...company, tin: e.target.value })} /></div>
            <div><label className="label">NBE Account No.</label><input className="input" value={company.nbe_account_no} onChange={(e) => setCompany({ ...company, nbe_account_no: e.target.value })} /></div>
            <div><label className="label">BIN (BD)</label><input className="input" value={company.bin} onChange={(e) => setCompany({ ...company, bin: e.target.value })} /></div>
            <div><label className="label">PO Approval Limit</label><input className="input" type="number" step="0.01" value={company.po_approval_limit} onChange={(e) => setCompany({ ...company, po_approval_limit: e.target.value })} /></div>
          </div>
          <div><label className="label">Address</label><textarea className="input" rows={2} value={company.address} onChange={(e) => setCompany({ ...company, address: e.target.value })} /></div>
          <div className="flex justify-end"><button type="submit" className="btn-primary">Save Settings</button></div>
        </form>
      ) : tab === "rules" ? (
        rules.length === 0 ? <EmptyState title="No country rules configured" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Country</th><th>Type</th><th>Name</th><th>Rate %</th><th>Effective</th><th>Source</th></tr></thead>
              <tbody>
                {rules.map((r) => (
                  <tr key={r.id}>
                    <td className="font-semibold">{r.country_code}</td>
                    <td className="capitalize text-xs">{r.rule_type.replace(/_/g, " ")}</td>
                    <td className="font-medium">{r.name}</td>
                    <td>{r.rate ?? "—"}</td>
                    <td className="text-xs">{r.start_date}</td>
                    <td className="text-xs text-slate-500">{r.source_document}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : tab === "automation" ? (
        autos.length === 0 ? <EmptyState title="No automation rules" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Rule</th><th>Trigger</th><th>Human Approval</th><th>Enabled</th></tr></thead>
              <tbody>
                {autos.map((a) => (
                  <tr key={a.id}>
                    <td className="font-medium">{a.name}</td>
                    <td className="font-mono text-xs">{a.trigger_event}</td>
                    <td className="text-xs">{a.requires_human_approval ? "Required" : "Auto"}</td>
                    <td>{a.is_enabled ? "On" : "Off"}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : audits.length === 0 ? (
        <EmptyState title="No audit log entries visible for your role" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>When</th><th>Actor</th><th>Action</th><th>Object</th></tr></thead>
            <tbody>
              {audits.map((a) => (
                <tr key={a.id}>
                  <td className="text-xs">{new Date(a.at).toLocaleString()}</td>
                  <td>{a.actor_email || "system"}</td>
                  <td className="font-mono text-xs">{a.action}</td>
                  <td className="text-xs">{a.object_type} ({a.object_id.slice(0, 8)}…)</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
