"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { FileCode2, Hash, Pencil, ShieldCheck, Wallet } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { TRADE_CURRENCIES } from "@/lib/companyOptions";

interface SettingData {
  id: string;
  financial_settings: Record<string, unknown>;
  document_numbering: Record<string, unknown>;
  approval_policies: Record<string, unknown>;
  version: number;
}

const DEFAULT_NUMBERING: Record<string, string> = {
  quotation: "QT",
  proforma: "PI",
  sales_order: "SO",
  purchase_request: "PR",
  purchase_order: "PO",
  import_request: "IMP",
  shipment: "SHP",
  commercial_invoice: "CI",
  packing_list: "PL",
  goods_receipt: "GRN",
  payment: "PAY",
  journal_entry: "JE",
};

const NUMBERING_LABELS: Record<string, string> = {
  quotation: "Quotation",
  proforma: "Proforma Invoice",
  sales_order: "Sales Order",
  purchase_request: "Purchase Request",
  purchase_order: "Purchase Order",
  import_request: "Import Request",
  shipment: "Shipment",
  commercial_invoice: "Commercial Invoice",
  packing_list: "Packing List",
  goods_receipt: "Goods Receipt (GRN)",
  payment: "Payment",
  journal_entry: "Journal Entry",
};

export default function CompanySettingsPage() {
  const [editOpen, setEditOpen] = useState(false);
  const [tab, setTab] = useState<"financial" | "numbering" | "approvals" | "json">("financial");
  const [version, setVersion] = useState(1);
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const [fin, setFin] = useState({
    reporting_currency: "ETB",
    default_tax_rate_pct: "15.00",
    rounding_mode: "half_up",
    default_payment_terms: "LC at Sight",
    fx_rate_source: "manual",
    allow_negative_stock: false,
    auto_post_landed_cost: false,
    lock_closed_periods: true,
    decimal_places: 2,
  });

  const [numYear, setNumYear] = useState(true);
  const [numPad, setNumPad] = useState(4);
  const [prefixes, setPrefixes] = useState<Record<string, string>>(DEFAULT_NUMBERING);

  const [pol, setPol] = useState({
    require_import_approval: true,
    require_po_approval: true,
    po_auto_approve_below: "0.00",
    payment_maker_checker: true,
    excess_receipt_approval: true,
    require_rejection_reason: true,
    expense_variance_alert_pct: "10",
    escalation_hours: 48,
    currency: "ETB",
  });

  const [rawFin, setRawFin] = useState("{}");
  const [rawNum, setRawNum] = useState("{}");
  const [rawPol, setRawPol] = useState("{}");

  useEffect(() => {
    api
      .get<SettingData>("company/settings")
      .then((d) => {
        setVersion(d.version);
        const f = d.financial_settings || {};
        const n = d.document_numbering || {};
        const a = d.approval_policies || {};

        setFin({
          reporting_currency: String(f.reporting_currency ?? "ETB"),
          default_tax_rate_pct: String(f.default_tax_rate_pct ?? "15.00"),
          rounding_mode: String(f.rounding_mode ?? "half_up"),
          default_payment_terms: String(f.default_payment_terms ?? "LC at Sight"),
          fx_rate_source: String(f.fx_rate_source ?? "manual"),
          allow_negative_stock: Boolean(f.allow_negative_stock ?? false),
          auto_post_landed_cost: Boolean(f.auto_post_landed_cost ?? false),
          lock_closed_periods: Boolean(f.lock_closed_periods ?? true),
          decimal_places: Number(f.decimal_places ?? 2),
        });

        setNumYear(n.include_year !== undefined ? Boolean(n.include_year) : true);
        setNumPad(Number(n.padding ?? 4));
        const loadedPrefixes: Record<string, string> = { ...DEFAULT_NUMBERING };
        for (const k of Object.keys(DEFAULT_NUMBERING)) {
          if (typeof n[k] === "string") loadedPrefixes[k] = n[k] as string;
        }
        setPrefixes(loadedPrefixes);

        setPol({
          require_import_approval: Boolean(a.require_import_approval ?? true),
          require_po_approval: Boolean(a.require_po_approval ?? true),
          po_auto_approve_below: String(a.po_auto_approve_below ?? "0.00"),
          payment_maker_checker: Boolean(a.payment_maker_checker ?? true),
          excess_receipt_approval: Boolean(a.excess_receipt_approval ?? true),
          require_rejection_reason: Boolean(a.require_rejection_reason ?? true),
          expense_variance_alert_pct: String(a.expense_variance_alert_pct ?? "10"),
          escalation_hours: Number(a.escalation_hours ?? 48),
          currency: String(a.currency ?? "ETB"),
        });

        setRawFin(JSON.stringify(f, null, 2));
        setRawNum(JSON.stringify(n, null, 2));
        setRawPol(JSON.stringify(a, null, 2));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const openEditTab = (target: "financial" | "numbering" | "approvals" | "json") => {
    setTab(target);
    setEditOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSaving(true);
    try {
      let payload;
      if (tab === "json") {
        payload = {
          version,
          financial_settings: JSON.parse(rawFin || "{}"),
          document_numbering: JSON.parse(rawNum || "{}"),
          approval_policies: JSON.parse(rawPol || "{}"),
        };
      } else {
        const finObj = { ...fin };
        const numObj = { include_year: numYear, padding: numPad, ...prefixes };
        const polObj = { ...pol };
        payload = {
          version,
          financial_settings: finObj,
          document_numbering: numObj,
          approval_policies: polObj,
        };
        setRawFin(JSON.stringify(finObj, null, 2));
        setRawNum(JSON.stringify(numObj, null, 2));
        setRawPol(JSON.stringify(polObj, null, 2));
      }
      const updated = await api.patch<SettingData>("company/settings", payload);
      setVersion(updated.version);
      setEditOpen(false);
      setSuccess("Company settings saved and audited.");
    } catch (err) {
      setError(err instanceof SyntaxError ? "Invalid JSON format." : (err as ApiError).message);
    } finally {
      setSaving(false);
    }
  };

  const sampleNumber = (prefix: string) => {
    const seq = "1".padStart(Math.max(2, Math.min(8, numPad || 4)), "0");
    return numYear ? `${prefix}-${new Date().getFullYear()}-${seq}` : `${prefix}-${seq}`;
  };

  const Row = ({ label, value, badge }: { label: string; value?: string; badge?: boolean }) => (
    <div className="flex items-center justify-between gap-3 border-b border-slate-100 py-2.5 text-xs last:border-0 dark:border-slate-800/80">
      <dt className="font-medium text-slate-500">{label}</dt>
      <dd className="text-right font-semibold text-slate-900 dark:text-white">
        {badge !== undefined ? <StatusBadge status={badge ? "active" : "inactive"} /> : value}
      </dd>
    </div>
  );

  return (
    <AppShell>
      <PageHeader
        title="Company Settings"
        subtitle="Financial rules, document numbering prefixes, and approval policies"
        badge={`v${version}`}
        actions={
          <div className="flex gap-2">
            <Link href="/automation" className="btn-secondary">Approval Workflows</Link>
            <button className="btn-primary" onClick={() => openEditTab("financial")}>
              <Pencil className="h-4 w-4" /> Edit Settings
            </button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          {/* Card 1: Financial & Tax Rules */}
          <div className="card flex flex-col justify-between p-5">
            <div>
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Wallet className="h-4 w-4 text-brand-600" />
                  <h2 className="text-sm font-semibold">Financial &amp; Tax Rules</h2>
                </div>
                <button className="text-xs font-semibold text-brand-600 hover:underline" onClick={() => openEditTab("financial")}>Edit</button>
              </div>
              <dl>
                <Row label="Reporting Currency" value={fin.reporting_currency} />
                <Row label="Default Tax Rate" value={`${fin.default_tax_rate_pct}%`} />
                <Row label="Rounding Mode" value={fin.rounding_mode === "half_even" ? "Half Even (Banker's)" : "Half Up (Standard)"} />
                <Row label="Payment Terms" value={fin.default_payment_terms} />
                <Row label="FX Rate Source" value={fin.fx_rate_source.replace(/_/g, " ").toUpperCase()} />
                <Row label="Decimal Places" value={`${fin.decimal_places} decimals`} />
                <Row label="Lock Closed Periods" badge={fin.lock_closed_periods} />
                <Row label="Allow Negative Stock" badge={fin.allow_negative_stock} />
                <Row label="Auto-Draft Landed Cost" badge={fin.auto_post_landed_cost} />
              </dl>
            </div>
          </div>

          {/* Card 2: Approval Policies */}
          <div className="card flex flex-col justify-between p-5">
            <div>
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <ShieldCheck className="h-4 w-4 text-emerald-600" />
                  <h2 className="text-sm font-semibold">Approval Policies</h2>
                </div>
                <button className="text-xs font-semibold text-brand-600 hover:underline" onClick={() => openEditTab("approvals")}>Edit</button>
              </div>
              <dl>
                <Row label="Policy Currency" value={pol.currency} />
                <Row label="PO Auto-Approve Below" value={pol.po_auto_approve_below} />
                <Row label="Variance Alert" value={`${pol.expense_variance_alert_pct}%`} />
                <Row label="Escalation Timeout" value={`${pol.escalation_hours} hrs`} />
                <Row label="Import Approval Required" badge={pol.require_import_approval} />
                <Row label="PO Approval Required" badge={pol.require_po_approval} />
                <Row label="Payment Maker-Checker" badge={pol.payment_maker_checker} />
                <Row label="Excess Receipt Approval" badge={pol.excess_receipt_approval} />
                <Row label="Rejection Reason Required" badge={pol.require_rejection_reason} />
              </dl>
            </div>
          </div>

          {/* Card 3: Document Numbering */}
          <div className="card flex flex-col justify-between p-5">
            <div>
              <div className="mb-3 flex items-center justify-between">
                <div className="flex items-center gap-2">
                  <Hash className="h-4 w-4 text-sky-600" />
                  <h2 className="text-sm font-semibold">Document Numbering</h2>
                </div>
                <button className="text-xs font-semibold text-brand-600 hover:underline" onClick={() => openEditTab("numbering")}>Edit</button>
              </div>
              <div className="mb-3 flex gap-2 text-[11px]">
                <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  Year: {numYear ? "Included" : "Off"}
                </span>
                <span className="rounded-md bg-slate-100 px-2 py-0.5 font-medium text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                  Padding: {numPad} digits
                </span>
              </div>
              <dl className="max-h-72 overflow-y-auto pr-1">
                {Object.keys(DEFAULT_NUMBERING).map((k) => (
                  <div key={k} className="flex items-center justify-between border-b border-slate-100 py-1.5 text-xs last:border-0 dark:border-slate-800/80">
                    <dt className="text-slate-500">{NUMBERING_LABELS[k]}</dt>
                    <dd className="font-mono font-semibold text-slate-800 dark:text-slate-100">{sampleNumber(prefixes[k] || DEFAULT_NUMBERING[k])}</dd>
                  </div>
                ))}
              </dl>
            </div>
            <button
              type="button"
              onClick={() => openEditTab("json")}
              className="mt-4 flex items-center justify-center gap-1.5 rounded-lg border border-slate-200 px-3 py-2 text-xs font-medium text-slate-600 hover:bg-slate-50 dark:border-slate-800 dark:text-slate-300 dark:hover:bg-slate-800/60"
            >
              <FileCode2 className="h-3.5 w-3.5" /> View / Edit Advanced JSON
            </button>
          </div>
        </div>
      )}

      {/* Edit Modal */}
      <Modal open={editOpen} title="Edit Company Settings" onClose={() => setEditOpen(false)} wide>
        <form onSubmit={save} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div className="flex flex-wrap gap-2 border-b border-slate-200 pb-3 dark:border-slate-800">
            {([
              ["financial", "Financial & Tax Rules"],
              ["approvals", "Approval Policies"],
              ["numbering", "Document Numbering"],
              ["json", "Advanced JSON"],
            ] as const).map(([id, label]) => (
              <button
                key={id}
                type="button"
                onClick={() => setTab(id)}
                className={`rounded-lg px-3 py-1.5 text-xs font-semibold transition ${tab === id ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}
              >
                {label}
              </button>
            ))}
          </div>

          {tab === "financial" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className="label">Reporting Currency</label>
                  <select className="input" value={fin.reporting_currency} onChange={(e) => setFin({ ...fin, reporting_currency: e.target.value })}>
                    {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label">Default Tax Rate (%)</label>
                  <input className="input" type="number" step="0.01" min="0" value={fin.default_tax_rate_pct} onChange={(e) => setFin({ ...fin, default_tax_rate_pct: e.target.value })} />
                </div>
                <div>
                  <label className="label">Rounding Mode</label>
                  <select className="input" value={fin.rounding_mode} onChange={(e) => setFin({ ...fin, rounding_mode: e.target.value })}>
                    <option value="half_up">Half Up (Standard)</option>
                    <option value="half_even">Half Even (Banker&apos;s)</option>
                  </select>
                </div>
                <div>
                  <label className="label">Default Payment Terms</label>
                  <select className="input" value={fin.default_payment_terms} onChange={(e) => setFin({ ...fin, default_payment_terms: e.target.value })}>
                    <option value="LC at Sight">LC at Sight</option>
                    <option value="LC 30 Days">LC 30 Days</option>
                    <option value="CAD">CAD (Cash Against Documents)</option>
                    <option value="TT 100% Advance">TT 100% Advance</option>
                    <option value="TT 30/70">TT 30% Advance / 70% Balance</option>
                    <option value="Net 30">Net 30</option>
                  </select>
                </div>
                <div>
                  <label className="label">FX Rate Source</label>
                  <select className="input" value={fin.fx_rate_source} onChange={(e) => setFin({ ...fin, fx_rate_source: e.target.value })}>
                    <option value="manual">Manual Approved Entry</option>
                    <option value="nbe_official">Central Bank / NBE Official</option>
                    <option value="bank_quote">Commercial Bank Quote</option>
                  </select>
                </div>
                <div>
                  <label className="label">Money Decimal Places</label>
                  <select className="input" value={fin.decimal_places} onChange={(e) => setFin({ ...fin, decimal_places: Number(e.target.value) })}>
                    <option value={2}>2 decimals (0.00)</option>
                    <option value={4}>4 decimals (0.0000)</option>
                  </select>
                </div>
              </div>
              <div className="grid grid-cols-1 gap-2.5 border-t border-slate-100 pt-3 sm:grid-cols-2 dark:border-slate-800">
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={fin.lock_closed_periods} onChange={(e) => setFin({ ...fin, lock_closed_periods: e.target.checked })} /> Block posting to closed fiscal periods</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={fin.allow_negative_stock} onChange={(e) => setFin({ ...fin, allow_negative_stock: e.target.checked })} /> Allow negative stock (not recommended)</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={fin.auto_post_landed_cost} onChange={(e) => setFin({ ...fin, auto_post_landed_cost: e.target.checked })} /> Auto-prepare landed cost journal drafts</label>
              </div>
            </div>
          )}

          {tab === "approvals" && (
            <div className="space-y-4">
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                <div>
                  <label className="label">Policy Currency</label>
                  <select className="input" value={pol.currency} onChange={(e) => setPol({ ...pol, currency: e.target.value })}>
                    {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                  </select>
                </div>
                <div><label className="label">PO Auto-Approve Below</label><input className="input" type="number" step="0.01" min="0" value={pol.po_auto_approve_below} onChange={(e) => setPol({ ...pol, po_auto_approve_below: e.target.value })} /></div>
                <div><label className="label">Variance Alert (%)</label><input className="input" type="number" min="0" value={pol.expense_variance_alert_pct} onChange={(e) => setPol({ ...pol, expense_variance_alert_pct: e.target.value })} /></div>
                <div><label className="label">Escalation Timeout (Hours)</label><input className="input" type="number" min="1" value={pol.escalation_hours} onChange={(e) => setPol({ ...pol, escalation_hours: Number(e.target.value) || 48 })} /></div>
              </div>
              <div className="grid grid-cols-1 gap-2.5 border-t border-slate-100 pt-3 sm:grid-cols-2 dark:border-slate-800">
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={pol.require_import_approval} onChange={(e) => setPol({ ...pol, require_import_approval: e.target.checked })} /> Require approval for Import Requests</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={pol.require_po_approval} onChange={(e) => setPol({ ...pol, require_po_approval: e.target.checked })} /> Require approval for Purchase Orders</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={pol.payment_maker_checker} onChange={(e) => setPol({ ...pol, payment_maker_checker: e.target.checked })} /> Enforce maker-checker on Payments</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={pol.excess_receipt_approval} onChange={(e) => setPol({ ...pol, excess_receipt_approval: e.target.checked })} /> Require approval for excess receipt</label>
                <label className="flex cursor-pointer items-center gap-2 text-xs"><input type="checkbox" checked={pol.require_rejection_reason} onChange={(e) => setPol({ ...pol, require_rejection_reason: e.target.checked })} /> Mandatory rejection reason</label>
              </div>
            </div>
          )}

          {tab === "numbering" && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center gap-6 rounded-xl bg-slate-50 p-3 text-xs dark:bg-slate-800/50">
                <label className="flex cursor-pointer items-center gap-2 font-medium"><input type="checkbox" checked={numYear} onChange={(e) => setNumYear(e.target.checked)} /> Include Year ({new Date().getFullYear()})</label>
                <div className="flex items-center gap-2">
                  <label className="font-semibold text-slate-500">Padding</label>
                  <input className="input w-20 py-1 text-xs" type="number" min={2} max={8} value={numPad} onChange={(e) => setNumPad(Number(e.target.value) || 4)} />
                </div>
              </div>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
                {Object.keys(DEFAULT_NUMBERING).map((key) => (
                  <div key={key} className="rounded-xl border border-slate-200 p-2.5 dark:border-slate-800">
                    <label className="label">{NUMBERING_LABELS[key]}</label>
                    <input className="input font-mono text-xs uppercase" value={prefixes[key] || ""} onChange={(e) => setPrefixes({ ...prefixes, [key]: e.target.value.toUpperCase() })} />
                    <p className="mt-1 font-mono text-[10px] text-slate-400">Preview: {sampleNumber(prefixes[key] || DEFAULT_NUMBERING[key])}</p>
                  </div>
                ))}
              </div>
            </div>
          )}

          {tab === "json" && (
            <div className="space-y-3">
              <div><label className="label">Financial Settings (JSON)</label><textarea className="input font-mono text-xs" rows={5} value={rawFin} onChange={(e) => setRawFin(e.target.value)} /></div>
              <div><label className="label">Document Numbering Prefixes (JSON)</label><textarea className="input font-mono text-xs" rows={5} value={rawNum} onChange={(e) => setRawNum(e.target.value)} /></div>
              <div><label className="label">Approval Policies (JSON)</label><textarea className="input font-mono text-xs" rows={5} value={rawPol} onChange={(e) => setRawPol(e.target.value)} /></div>
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setEditOpen(false)}>Cancel</button>
            <button type="submit" disabled={saving} className="btn-primary">
              {saving ? "Saving..." : "Save Company Settings"}
            </button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
