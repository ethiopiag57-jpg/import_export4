"use client";
import React, { useCallback, useEffect, useState } from "react";
import { AlertTriangle, Building2, Mail, Pencil, Plus, Search, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";
import { TRADE_COUNTRIES, TRADE_CURRENCIES } from "@/lib/companyOptions";

const INCOTERMS = ["EXW", "FCA", "FOB", "CFR", "CIF", "CPT", "CIP", "DAP", "DPU", "DDP"];
const PAYMENT_TERMS_OPTIONS = [
  "LC at Sight",
  "LC 30 Days",
  "LC 60 Days",
  "LC 90 Days",
  "CAD (Cash Against Documents)",
  "TT 100% Advance",
  "TT 30% Advance / 70% Balance",
  "Net 30",
  "Net 60",
  "Open Account",
];

interface PartnerAddress { id: string; kind: string; address_text: string; city: string; country: string; is_primary: boolean; }
interface PartnerContact { id: string; person: string; title?: string; phone: string; email: string; is_primary?: boolean; }
interface PartnerBank { id: string; bank_name: string; branch?: string; swift_code: string; currency: string; account_no_display: string; }
interface PartnerDispute { id: string; subject: string; description: string; severity: string; status: string; created_at: string; }
interface PartnerComm { id: string; channel: string; subject: string; summary: string; communicated_at: string; }
interface LicenceAlert { partner_id: string; name: string; partner_type: string; licence_expiry: string; days_left: number; severity: string; }

interface Partner {
  id: string;
  partner_type: string;
  name: string;
  country: string;
  registration_no: string;
  tax_id: string;
  email: string;
  phone: string;
  preferred_currency: string;
  payment_terms: string;
  delivery_terms: string;
  credit_limit: string;
  verification_status: string;
  bin_vat: string;
  erc_no: string;
  erc_date: string | null;
  irc_no: string;
  irc_date: string | null;
  cnf_registration_no: string;
  port: string;
  licence_expiry: string | null;
  notes: string;
  is_active: boolean;
  duplicate_warning: boolean;
  version: number;
  addresses: PartnerAddress[];
  bank_accounts: PartnerBank[];
  contacts: PartnerContact[];
}

export default function PartnersPage() {
  const [items, setItems] = useState<Partner[]>([]);
  const [licenceAlerts, setLicenceAlerts] = useState<LicenceAlert[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Partner | null>(null);
  const [selected, setSelected] = useState<Partner | null>(null);
  const [detailTab, setDetailTab] = useState<"overview" | "contacts" | "banks" | "disputes" | "comms">("overview");
  const [disputes, setDisputes] = useState<PartnerDispute[]>([]);
  const [comms, setComms] = useState<PartnerComm[]>([]);

  const emptyForm = {
    partner_type: "buyer", name: "", country: "ET", registration_no: "", tax_id: "", email: "", phone: "",
    preferred_currency: "USD", payment_terms: "", delivery_terms: "", credit_limit: "0.00",
    bin_vat: "", erc_no: "", erc_date: "", irc_no: "", irc_date: "",
    cnf_registration_no: "", port: "", licence_expiry: "", notes: "",
  };
  const [form, setForm] = useState(emptyForm);

  // Inline sub-resource forms
  const [newContact, setNewContact] = useState({ person: "", title: "", email: "", phone: "" });
  const [newAddr, setNewAddr] = useState({ kind: "billing", address_text: "", city: "", country: "ET" });
  const [newBank, setNewBank] = useState({ bank_name: "", branch: "", account_no: "", swift_code: "", currency: "USD" });
  const [newDispute, setNewDispute] = useState({ subject: "", description: "", severity: "medium" });
  const [newComm, setNewComm] = useState({ channel: "email", subject: "", summary: "" });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (typeFilter) qs.set("partner_type", typeFilter);
      const [data, alerts] = await Promise.all([
        api.get<PagedResponse<Partner>>(`partners${qs.toString() ? "?" + qs.toString() : ""}`),
        api.get<LicenceAlert[]>("partners/licence-alerts").catch(() => [] as LicenceAlert[]),
      ]);
      const list = unwrapList(data);
      setItems(list);
      setLicenceAlerts(Array.isArray(alerts) ? alerts : []);
      setSelected((prev) => (prev ? list.find((p) => p.id === prev.id) || null : null));
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter]);

  useEffect(() => { load(); }, [load]);

  const loadSubRecords = useCallback(async (partnerId: string) => {
    const [d, c] = await Promise.all([
      api.get<PartnerDispute[]>(`partners/${partnerId}/disputes`).catch(() => [] as PartnerDispute[]),
      api.get<PartnerComm[]>(`partners/${partnerId}/communications`).catch(() => [] as PartnerComm[]),
    ]);
    setDisputes(Array.isArray(d) ? d : []);
    setComms(Array.isArray(c) ? c : []);
  }, []);

  const openPartner = (p: Partner) => {
    setSelected(p);
    setDetailTab("overview");
    loadSubRecords(p.id);
  };

  const openNew = () => { setEditing(null); setForm(emptyForm); setOpen(true); };

  const openEdit = (p: Partner) => {
    setEditing(p);
    setForm({
      partner_type: p.partner_type, name: p.name, country: p.country || "ET",
      registration_no: p.registration_no || "", tax_id: p.tax_id || "", email: p.email || "", phone: p.phone || "",
      preferred_currency: p.preferred_currency || "USD", payment_terms: p.payment_terms || "",
      delivery_terms: p.delivery_terms || "", credit_limit: p.credit_limit || "0.00",
      bin_vat: p.bin_vat || "", erc_no: p.erc_no || "", erc_date: p.erc_date || "",
      irc_no: p.irc_no || "", irc_date: p.irc_date || "",
      cnf_registration_no: p.cnf_registration_no || "", port: p.port || "",
      licence_expiry: p.licence_expiry || "", notes: p.notes || "",
    });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const payload = {
      ...form,
      erc_date: form.erc_date || null,
      irc_date: form.irc_date || null,
      licence_expiry: form.licence_expiry || null,
      credit_limit: form.credit_limit || "0.00",
    };
    try {
      if (editing) {
        await api.patch(`partners/${editing.id}`, { ...payload, version: editing.version });
        setSuccess("Partner updated.");
      } else {
        await api.post("partners", payload);
        setSuccess("Partner created.");
      }
      setOpen(false);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const verifyPartner = async (p: Partner, statusVal: "verified" | "rejected") => {
    setError("");
    try {
      await api.post(`partners/${p.id}/verify`, { status: statusVal });
      setSuccess(`${p.name} marked as ${statusVal}.`);
      load();
    } catch (e) { setError((e as ApiError).message); }
  };

  const addContact = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post(`partners/${selected.id}/contacts`, newContact);
      setNewContact({ person: "", title: "", email: "", phone: "" });
      setSuccess("Contact added.");
      load();
    } catch (err) { setError((err as ApiError).message); }
  };

  const addAddress = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post(`partners/${selected.id}/addresses`, newAddr);
      setNewAddr({ kind: "billing", address_text: "", city: "", country: "ET" });
      setSuccess("Address added.");
      load();
    } catch (err) { setError((err as ApiError).message); }
  };

  const addBank = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post(`partners/${selected.id}/banks`, newBank);
      setNewBank({ bank_name: "", branch: "", account_no: "", swift_code: "", currency: "USD" });
      setSuccess("Bank account added.");
      load();
    } catch (err) { setError((err as ApiError).message); }
  };

  const addDispute = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post(`partners/${selected.id}/disputes`, newDispute);
      setNewDispute({ subject: "", description: "", severity: "medium" });
      setSuccess("Dispute recorded.");
      loadSubRecords(selected.id);
    } catch (err) { setError((err as ApiError).message); }
  };

  const addComm = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    try {
      await api.post(`partners/${selected.id}/communications`, newComm);
      setNewComm({ channel: "email", subject: "", summary: "" });
      setSuccess("Communication logged.");
      loadSubRecords(selected.id);
    } catch (err) { setError((err as ApiError).message); }
  };

  return (
    <AppShell>
      <PageHeader
        title="Business Partners"
        subtitle="Buyers, suppliers, sellers, shippers, C&F agents, contacts, addresses, bank accounts, disputes & verification"
        badge={`${items.length} partners`}
        actions={<button className="btn-primary" onClick={openNew}><Plus className="h-4 w-4" /> New Partner</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {licenceAlerts.length > 0 && (
        <div className="mb-4 flex items-center gap-3 rounded-xl border border-amber-200 bg-amber-50 px-4 py-3 text-xs text-amber-800 dark:border-amber-900/50 dark:bg-amber-950/30 dark:text-amber-300">
          <AlertTriangle className="h-4 w-4 shrink-0" />
          <span>
            <strong>{licenceAlerts.length} expiring trade licence(s):</strong>{" "}
            {licenceAlerts.slice(0, 3).map((a) => `${a.name} (${a.days_left < 0 ? "expired" : `${a.days_left}d left`})`).join(" · ")}
          </span>
        </div>
      )}

      <div className="card mb-5 flex flex-col gap-3 p-4 sm:flex-row sm:items-center">
        <div className="relative flex-1">
          <Search className="pointer-events-none absolute left-3.5 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
          <input className="input pl-10" placeholder="Search by name, email, tax ID, or C&F registration..." value={search} onChange={(e) => setSearch(e.target.value)} />
        </div>
        <select className="input sm:w-48" value={typeFilter} onChange={(e) => setTypeFilter(e.target.value)}>
          <option value="">All partner types</option>
          <option value="buyer">Buyer</option>
          <option value="supplier">Supplier</option>
          <option value="seller">Seller</option>
          <option value="shipper">Shipper</option>
          <option value="cnf">C&amp;F Agent</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState title="No partners found" description="Create your first buyer, supplier, seller, shipper, or C&F agent." icon={<Building2 className="h-5 w-5" />} />
      ) : (
        <div className="card overflow-hidden">
          <div className="table-wrap">
            <table className="data-table">
              <thead>
                <tr>
                  <th>Partner</th>
                  <th>Type</th>
                  <th>Country</th>
                  <th>Tax / Reg</th>
                  <th>Verification</th>
                  <th>Contacts &amp; Banks</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.id} className="cursor-pointer" onClick={() => openPartner(p)}>
                    <td>
                      <p className="font-semibold text-slate-900 dark:text-white">{p.name}</p>
                      <p className="text-xs text-slate-400">{p.email || "No email"}{p.phone ? ` · ${p.phone}` : ""}</p>
                      {p.duplicate_warning && <span className="mt-0.5 inline-block text-[10px] font-semibold text-amber-600">Possible duplicate</span>}
                    </td>
                    <td className="capitalize text-xs font-medium">{p.partner_type}</td>
                    <td className="font-mono text-xs">{p.country}</td>
                    <td className="font-mono text-xs">{p.tax_id || p.cnf_registration_no || p.registration_no || "—"}</td>
                    <td><StatusBadge status={p.verification_status || "unverified"} /></td>
                    <td className="text-xs text-slate-500">{p.contacts?.length || 0} contacts · {p.bank_accounts?.length || 0} banks</td>
                    <td className="text-right" onClick={(e) => e.stopPropagation()}>
                      <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => openEdit(p)}>Edit</button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      )}

      <SlideOver
        open={Boolean(selected)}
        title={selected?.name || ""}
        subtitle={selected ? `${selected.partner_type.toUpperCase()} · ${selected.country}` : undefined}
        onClose={() => setSelected(null)}
      >
        {selected && (
          <div className="space-y-4 text-sm">
            <div className="flex flex-wrap gap-1.5 border-b border-slate-200 pb-2 dark:border-slate-800">
              {([
                ["overview", "Overview"],
                ["contacts", `Contacts (${selected.contacts?.length || 0})`],
                ["banks", `Banks (${selected.bank_accounts?.length || 0})`],
                ["disputes", `Disputes (${disputes.length})`],
                ["comms", `Comms (${comms.length})`],
              ] as const).map(([id, label]) => (
                <button
                  key={id}
                  type="button"
                  onClick={() => setDetailTab(id)}
                  className={`rounded-lg px-2.5 py-1 text-xs font-medium ${detailTab === id ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}
                >
                  {label}
                </button>
              ))}
            </div>

            {detailTab === "overview" && (
              <div className="space-y-4">
                <div className="flex flex-wrap gap-2">
                  <button className="btn-primary text-xs" onClick={() => openEdit(selected)}><Pencil className="h-3.5 w-3.5" /> Edit Partner</button>
                  <button className="btn-secondary text-xs text-emerald-700" onClick={() => verifyPartner(selected, "verified")}>Verify</button>
                  <button className="btn-secondary text-xs text-rose-600" onClick={() => verifyPartner(selected, "rejected")}>Reject</button>
                  <button
                    className="btn-secondary text-xs"
                    onClick={async () => {
                      try {
                        await api.post(`partners/${selected.id}/screen`, { decision: "clear", match_score: "0.00", reason: "Cleared via UI" });
                        setSuccess("Partner screening recorded.");
                        load();
                      } catch (e) { setError((e as ApiError).message); }
                    }}
                  >
                    <ShieldCheck className="h-3.5 w-3.5" /> Log Screening
                  </button>
                </div>

                <div className="grid grid-cols-2 gap-3 text-xs">
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">Registration / Tax ID</p>
                    <p className="mt-1 font-mono font-semibold">{selected.registration_no || "—"} / {selected.tax_id || "—"}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">Verification</p>
                    <div className="mt-1"><StatusBadge status={selected.verification_status || "unverified"} /></div>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">Currency / Credit Limit</p>
                    <p className="mt-1 font-mono font-semibold">{selected.preferred_currency || "USD"} · {selected.credit_limit || "0.00"}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">Payment / Delivery Terms</p>
                    <p className="mt-1 font-semibold">{selected.payment_terms || "—"} · {selected.delivery_terms || "—"}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">BIN / ERC / IRC</p>
                    <p className="mt-1 font-mono">{selected.bin_vat || "—"} / {selected.erc_no || "—"} / {selected.irc_no || "—"}</p>
                  </div>
                  <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="text-[10px] font-semibold uppercase text-slate-400">C&amp;F Reg / Port / Expiry</p>
                    <p className="mt-1 font-mono">{selected.cnf_registration_no || "—"} · {selected.port || "—"} · {selected.licence_expiry || "—"}</p>
                  </div>
                </div>
                {selected.notes && (
                  <div className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                    <p className="mb-1 text-[10px] font-semibold uppercase text-slate-400">Notes</p>
                    <p className="text-slate-600 dark:text-slate-300">{selected.notes}</p>
                  </div>
                )}
              </div>
            )}

            {detailTab === "contacts" && (
              <div className="space-y-4 text-xs">
                <form onSubmit={addContact} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold text-slate-600 dark:text-slate-300">Add Contact Person</p>
                  <div className="grid grid-cols-2 gap-2">
                    <input className="input py-1.5 text-xs" required placeholder="Full name" value={newContact.person} onChange={(e) => setNewContact({ ...newContact, person: e.target.value })} />
                    <input className="input py-1.5 text-xs" placeholder="Job title" value={newContact.title} onChange={(e) => setNewContact({ ...newContact, title: e.target.value })} />
                    <input className="input py-1.5 text-xs" type="email" placeholder="Email" value={newContact.email} onChange={(e) => setNewContact({ ...newContact, email: e.target.value })} />
                    <input className="input py-1.5 text-xs" placeholder="Phone" value={newContact.phone} onChange={(e) => setNewContact({ ...newContact, phone: e.target.value })} />
                  </div>
                  <button type="submit" className="btn-primary px-3 py-1 text-xs">Add Contact</button>
                </form>

                {selected.contacts?.length ? selected.contacts.map((c) => (
                  <div key={c.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="font-semibold">{c.person}{c.title ? ` — ${c.title}` : ""}</p>
                    <p className="flex items-center gap-1.5 text-slate-500"><Mail className="h-3 w-3" /> {c.email || "—"} {c.phone ? `· ${c.phone}` : ""}</p>
                  </div>
                )) : <p className="text-slate-400">No contacts added yet.</p>}

                <form onSubmit={addAddress} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold text-slate-600 dark:text-slate-300">Add Address</p>
                  <div className="grid grid-cols-3 gap-2">
                    <select className="input py-1.5 text-xs" value={newAddr.kind} onChange={(e) => setNewAddr({ ...newAddr, kind: e.target.value })}>
                      <option value="billing">Billing</option>
                      <option value="shipping">Shipping</option>
                      <option value="registered">Registered</option>
                      <option value="office">Office</option>
                    </select>
                    <input className="input py-1.5 text-xs" placeholder="City" value={newAddr.city} onChange={(e) => setNewAddr({ ...newAddr, city: e.target.value })} />
                    <select className="input py-1.5 text-xs" value={newAddr.country} onChange={(e) => setNewAddr({ ...newAddr, country: e.target.value })}>
                      {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code}</option>)}
                    </select>
                  </div>
                  <input className="input py-1.5 text-xs" required placeholder="Street / full address" value={newAddr.address_text} onChange={(e) => setNewAddr({ ...newAddr, address_text: e.target.value })} />
                  <button type="submit" className="btn-primary px-3 py-1 text-xs">Add Address</button>
                </form>

                {selected.addresses?.length ? selected.addresses.map((a) => (
                  <div key={a.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="font-semibold capitalize">{a.kind} Address</p>
                    <p className="text-slate-500">{a.address_text}{a.city ? `, ${a.city}` : ""}{a.country ? ` (${a.country})` : ""}</p>
                  </div>
                )) : <p className="text-slate-400">No addresses added yet.</p>}
              </div>
            )}

            {detailTab === "banks" && (
              <div className="space-y-4 text-xs">
                <form onSubmit={addBank} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold text-slate-600 dark:text-slate-300">Add Bank Account</p>
                  <div className="grid grid-cols-2 gap-2">
                    <input className="input py-1.5 text-xs" required placeholder="Bank name" value={newBank.bank_name} onChange={(e) => setNewBank({ ...newBank, bank_name: e.target.value })} />
                    <input className="input py-1.5 text-xs" placeholder="Branch" value={newBank.branch} onChange={(e) => setNewBank({ ...newBank, branch: e.target.value })} />
                    <input className="input py-1.5 text-xs" required placeholder="Account number" value={newBank.account_no} onChange={(e) => setNewBank({ ...newBank, account_no: e.target.value })} />
                    <input className="input py-1.5 text-xs" placeholder="SWIFT / BIC (8 or 11 chars)" value={newBank.swift_code} onChange={(e) => setNewBank({ ...newBank, swift_code: e.target.value.toUpperCase() })} />
                    <select className="input py-1.5 text-xs" value={newBank.currency} onChange={(e) => setNewBank({ ...newBank, currency: e.target.value })}>
                      {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code}</option>)}
                    </select>
                  </div>
                  <button type="submit" className="btn-primary px-3 py-1 text-xs">Add Bank Account</button>
                </form>

                {selected.bank_accounts?.length ? selected.bank_accounts.map((b) => (
                  <div key={b.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <p className="font-semibold">{b.bank_name} <span className="font-normal text-slate-400">({b.currency})</span></p>
                    <p className="font-mono text-slate-500">Acct: {b.account_no_display} · SWIFT: {b.swift_code || "—"}</p>
                  </div>
                )) : <p className="text-slate-400">No bank accounts added yet.</p>}
              </div>
            )}

            {detailTab === "disputes" && (
              <div className="space-y-4 text-xs">
                <form onSubmit={addDispute} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold text-slate-600 dark:text-slate-300">Log Dispute / Complaint</p>
                  <div className="grid grid-cols-3 gap-2">
                    <input className="input col-span-2 py-1.5 text-xs" required placeholder="Subject" value={newDispute.subject} onChange={(e) => setNewDispute({ ...newDispute, subject: e.target.value })} />
                    <select className="input py-1.5 text-xs" value={newDispute.severity} onChange={(e) => setNewDispute({ ...newDispute, severity: e.target.value })}>
                      <option value="low">Low</option>
                      <option value="medium">Medium</option>
                      <option value="high">High</option>
                      <option value="critical">Critical</option>
                    </select>
                  </div>
                  <textarea className="input py-1.5 text-xs" rows={2} required placeholder="Description" value={newDispute.description} onChange={(e) => setNewDispute({ ...newDispute, description: e.target.value })} />
                  <button type="submit" className="btn-primary px-3 py-1 text-xs">Record Dispute</button>
                </form>

                {disputes.length === 0 ? <p className="text-slate-400">No disputes recorded.</p> : disputes.map((d) => (
                  <div key={d.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="flex items-center justify-between">
                      <p className="font-semibold">{d.subject}</p>
                      <StatusBadge status={d.status} />
                    </div>
                    <p className="mt-1 text-slate-500">{d.description}</p>
                  </div>
                ))}
              </div>
            )}

            {detailTab === "comms" && (
              <div className="space-y-4 text-xs">
                <form onSubmit={addComm} className="space-y-2 rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="font-semibold text-slate-600 dark:text-slate-300">Log Communication</p>
                  <div className="grid grid-cols-3 gap-2">
                    <select className="input py-1.5 text-xs" value={newComm.channel} onChange={(e) => setNewComm({ ...newComm, channel: e.target.value })}>
                      <option value="email">Email</option>
                      <option value="phone">Phone</option>
                      <option value="meeting">Meeting</option>
                      <option value="note">Note</option>
                    </select>
                    <input className="input col-span-2 py-1.5 text-xs" required placeholder="Subject" value={newComm.subject} onChange={(e) => setNewComm({ ...newComm, subject: e.target.value })} />
                  </div>
                  <textarea className="input py-1.5 text-xs" rows={2} required placeholder="Summary of discussion" value={newComm.summary} onChange={(e) => setNewComm({ ...newComm, summary: e.target.value })} />
                  <button type="submit" className="btn-primary px-3 py-1 text-xs">Save Log</button>
                </form>

                {comms.length === 0 ? <p className="text-slate-400">No communication history yet.</p> : comms.map((c) => (
                  <div key={c.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                    <div className="flex justify-between font-semibold">
                      <span className="capitalize">{c.channel} — {c.subject}</span>
                      <span className="font-normal text-slate-400">{new Date(c.communicated_at).toLocaleDateString()}</span>
                    </div>
                    <p className="mt-1 text-slate-500">{c.summary}</p>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </SlideOver>

      <Modal open={open} title={editing ? `Edit Partner — ${editing.name}` : "New Partner"} onClose={() => setOpen(false)} wide>
        <form onSubmit={save} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Basic &amp; Legal Information</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              <div>
                <label className="label">Partner Type *</label>
                <select className="input" value={form.partner_type} onChange={(e) => setForm({ ...form, partner_type: e.target.value })}>
                  <option value="buyer">Buyer (Importer / Customer)</option>
                  <option value="supplier">Supplier (Vendor / Exporter)</option>
                  <option value="seller">Seller</option>
                  <option value="shipper">Shipper</option>
                  <option value="cnf">C&amp;F / Customs Clearing Agent</option>
                </select>
              </div>
              <div>
                <label className="label">Country *</label>
                <select className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}>
                  {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div className="sm:col-span-2"><label className="label">Legal Name *</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Company or partner legal name" /></div>
              <div><label className="label">Business Registration No.</label><input className="input" value={form.registration_no} onChange={(e) => setForm({ ...form, registration_no: e.target.value })} /></div>
              <div><label className="label">Tax ID / TIN</label><input className="input" value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} /></div>
              <div><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
              <div><label className="label">Phone</label><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
            </div>
          </div>

          {["buyer", "supplier", "seller"].includes(form.partner_type) && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">
                Commercial &amp; Payment Terms ({form.partner_type})
              </p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div>
                  <label className="label">Preferred Currency</label>
                  <select className="input" value={form.preferred_currency} onChange={(e) => setForm({ ...form, preferred_currency: e.target.value })}>
                    {TRADE_CURRENCIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label">Delivery Terms (Incoterm)</label>
                  <select className="input" value={form.delivery_terms} onChange={(e) => setForm({ ...form, delivery_terms: e.target.value })}>
                    <option value="">Select Incoterm...</option>
                    {INCOTERMS.map((i) => <option key={i} value={i}>{i}</option>)}
                  </select>
                </div>
                <div>
                  <label className="label">Payment Terms</label>
                  <select className="input" value={form.payment_terms} onChange={(e) => setForm({ ...form, payment_terms: e.target.value })}>
                    <option value="">Select Payment Terms...</option>
                    {PAYMENT_TERMS_OPTIONS.map((t) => <option key={t} value={t}>{t}</option>)}
                  </select>
                </div>
                {form.partner_type === "buyer" && (
                  <div><label className="label">Credit Limit</label><input className="input" type="number" step="0.01" min="0" value={form.credit_limit} onChange={(e) => setForm({ ...form, credit_limit: e.target.value })} /></div>
                )}
              </div>
            </div>
          )}

          {["supplier", "seller", "shipper"].includes(form.partner_type) && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Trade Licences (Seller / Supplier / Shipper)</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div><label className="label">BIN / VAT No.</label><input className="input" value={form.bin_vat} onChange={(e) => setForm({ ...form, bin_vat: e.target.value })} /></div>
                <div><label className="label">Licence Expiry</label><input className="input" type="date" value={form.licence_expiry} onChange={(e) => setForm({ ...form, licence_expiry: e.target.value })} /></div>
                <div><label className="label">ERC No.</label><input className="input" value={form.erc_no} onChange={(e) => setForm({ ...form, erc_no: e.target.value })} /></div>
                <div><label className="label">ERC Date</label><input className="input" type="date" value={form.erc_date} onChange={(e) => setForm({ ...form, erc_date: e.target.value })} /></div>
                <div><label className="label">IRC No.</label><input className="input" value={form.irc_no} onChange={(e) => setForm({ ...form, irc_no: e.target.value })} /></div>
                <div><label className="label">IRC Date</label><input className="input" type="date" value={form.irc_date} onChange={(e) => setForm({ ...form, irc_date: e.target.value })} /></div>
              </div>
            </div>
          )}

          {["cnf", "shipper"].includes(form.partner_type) && (
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">C&amp;F / Port Agent Details</p>
              <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
                <div><label className="label">C&amp;F Reg No.</label><input className="input" value={form.cnf_registration_no} onChange={(e) => setForm({ ...form, cnf_registration_no: e.target.value })} /></div>
                <div><label className="label">Port / Terminal</label><input className="input" value={form.port} onChange={(e) => setForm({ ...form, port: e.target.value })} placeholder="e.g. Djibouti, Modjo Dry Port" /></div>
                <div><label className="label">Licence Expiry</label><input className="input" type="date" value={form.licence_expiry} onChange={(e) => setForm({ ...form, licence_expiry: e.target.value })} /></div>
              </div>
            </div>
          )}

          <div>
            <label className="label">Notes</label>
            <textarea className="input" rows={2} value={form.notes} onChange={(e) => setForm({ ...form, notes: e.target.value })} placeholder="Special terms, reliability notes, compliance details..." />
          </div>

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">{editing ? "Save Changes" : "Save Partner"}</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
