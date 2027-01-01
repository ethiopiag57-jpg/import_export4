"use client";
import React, { useCallback, useEffect, useState } from "react";
import { Building2, Mail, Pencil, Plus, Search, ShieldCheck } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface Partner {
  id: string;
  partner_type: string;
  name: string;
  country: string;
  tax_id: string;
  email: string;
  phone: string;
  cnf_registration_no: string;
  port: string;
  licence_expiry: string | null;
  duplicate_warning: boolean;
  version: number;
  bank_accounts: { id: string; bank_name: string; swift_code: string; currency: string; account_no_display: string }[];
  contacts: { id: string; person: string; title?: string; phone: string; email: string }[];
}

export default function PartnersPage() {
  const [items, setItems] = useState<Partner[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [search, setSearch] = useState("");
  const [typeFilter, setTypeFilter] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<Partner | null>(null);
  const [selected, setSelected] = useState<Partner | null>(null);
  const [form, setForm] = useState({
    partner_type: "buyer", name: "", country: "ET", email: "", phone: "", tax_id: "", cnf_registration_no: "", licence_expiry: "",
  });

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const qs = new URLSearchParams();
      if (search) qs.set("search", search);
      if (typeFilter) qs.set("partner_type", typeFilter);
      const data = await api.get<PagedResponse<Partner>>(`partners${qs.toString() ? "?" + qs.toString() : ""}`);
      const list = unwrapList(data);
      setItems(list);
      setSelected((prev) => (prev ? list.find((p) => p.id === prev.id) || null : null));
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setLoading(false);
    }
  }, [search, typeFilter]);

  useEffect(() => {
    load();
  }, [load]);

  const openNew = () => {
    setEditing(null);
    setForm({ partner_type: "buyer", name: "", country: "ET", email: "", phone: "", tax_id: "", cnf_registration_no: "", licence_expiry: "" });
    setOpen(true);
  };

  const openEdit = (p: Partner) => {
    setEditing(p);
    setForm({
      partner_type: p.partner_type, name: p.name, country: p.country, email: p.email || "",
      phone: p.phone || "", tax_id: p.tax_id || "", cnf_registration_no: p.cnf_registration_no || "", licence_expiry: p.licence_expiry || "",
    });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const payload = { ...form, licence_expiry: form.licence_expiry || null };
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

  return (
    <AppShell>
      <PageHeader
        title="Business Partners"
        subtitle="Buyers, suppliers, sellers, shippers, C&F agents, contacts, and masked bank accounts"
        badge={`${items.length} partners`}
        actions={<button className="btn-primary" onClick={openNew}><Plus className="h-4 w-4" /> New Partner</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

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
          <option value="cnf">C&F Agent</option>
        </select>
      </div>

      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState title="No partners found" description="Create your first buyer, supplier, or C&F agent." icon={<Building2 className="h-5 w-5" />} />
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
                  <th>Contacts & Banks</th>
                  <th className="text-right">Action</th>
                </tr>
              </thead>
              <tbody>
                {items.map((p) => (
                  <tr key={p.id} className="cursor-pointer" onClick={() => setSelected(p)}>
                    <td>
                      <div className="flex items-center gap-3">
                        <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-brand-50 text-xs font-bold text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
                          {p.name.slice(0, 2).toUpperCase()}
                        </div>
                        <div>
                          <p className="font-semibold text-slate-900 dark:text-white">
                            {p.name}
                            {p.duplicate_warning && <span className="ml-2 rounded bg-amber-100 px-1.5 py-0.5 text-[10px] font-medium text-amber-800">Duplicate?</span>}
                          </p>
                          <p className="text-xs text-slate-400">{p.email || "No email"}</p>
                        </div>
                      </div>
                    </td>
                    <td><StatusBadge status={p.partner_type} /></td>
                    <td><span className="rounded bg-slate-100 px-2 py-0.5 text-xs font-semibold dark:bg-slate-800">{p.country}</span></td>
                    <td className="font-mono text-xs">{p.tax_id || p.cnf_registration_no || "—"}</td>
                    <td className="text-xs text-slate-500">
                      {p.contacts?.length || 0} contacts · {p.bank_accounts?.length || 0} banks
                    </td>
                    <td className="text-right" onClick={(e) => e.stopPropagation()}>
                      <button className="btn-ghost px-2.5 py-1 text-xs" onClick={() => openEdit(p)}>
                        <Pencil className="h-3.5 w-3.5" /> Edit
                      </button>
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
          <div className="space-y-6 text-sm">
            <div className="flex flex-wrap gap-2">
              <button className="btn-primary" onClick={() => openEdit(selected)}><Pencil className="h-4 w-4" /> Edit Partner</button>
              <button
                className="btn-secondary"
                onClick={async () => {
                  try {
                    await api.post(`partners/${selected.id}/screen`, { decision: "clear", match_score: "0.00", reason: "Cleared via UI" });
                    setSuccess("Partner screening recorded.");
                    load();
                  } catch (e) {
                    setError((e as ApiError).message);
                  }
                }}
              >
                <ShieldCheck className="h-4 w-4" /> Log Screening
              </button>
            </div>
            <div className="grid grid-cols-2 gap-3">
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Tax ID / C&F Reg</p>
                <p className="mt-1 font-mono text-xs font-semibold">{selected.tax_id || selected.cnf_registration_no || "—"}</p>
              </div>
              <div className="rounded-xl border border-slate-200 p-3.5 dark:border-slate-800">
                <p className="text-[10px] font-semibold uppercase text-slate-400">Licence Expiry</p>
                <p className="mt-1 font-semibold">{selected.licence_expiry || "—"}</p>
              </div>
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Contacts ({selected.contacts?.length || 0})</p>
              {selected.contacts?.length ? (
                <div className="space-y-2">
                  {selected.contacts.map((c) => (
                    <div key={c.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                      <p className="font-semibold">{c.person}</p>
                      <p className="flex items-center gap-1.5 text-xs text-slate-500"><Mail className="h-3 w-3" /> {c.email || "—"} {c.phone ? `· ${c.phone}` : ""}</p>
                    </div>
                  ))}
                </div>
              ) : <p className="text-xs text-slate-400">No contacts added yet.</p>}
            </div>
            <div>
              <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Bank Accounts (Masked by Role)</p>
              {selected.bank_accounts?.length ? (
                <div className="space-y-2">
                  {selected.bank_accounts.map((b) => (
                    <div key={b.id} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                      <p className="font-semibold">{b.bank_name} <span className="text-xs font-normal text-slate-400">({b.currency})</span></p>
                      <p className="font-mono text-xs text-slate-500">Acct: {b.account_no_display} · SWIFT: {b.swift_code || "—"}</p>
                    </div>
                  ))}
                </div>
              ) : <p className="text-xs text-slate-400">No bank accounts added yet.</p>}
            </div>
          </div>
        )}
      </SlideOver>

      <Modal open={open} title={editing ? "Edit Partner" : "New Partner"} onClose={() => setOpen(false)}>
        <form onSubmit={save} className="space-y-4">
          <div className="grid grid-cols-2 gap-3">
            <div>
              <label className="label">Type</label>
              <select className="input" value={form.partner_type} onChange={(e) => setForm({ ...form, partner_type: e.target.value })}>
                <option value="buyer">Buyer</option><option value="supplier">Supplier</option><option value="seller">Seller</option><option value="shipper">Shipper</option><option value="cnf">C&F Agent</option>
              </select>
            </div>
            <div><label className="label">Country (ISO-2)</label><input className="input" maxLength={2} value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value.toUpperCase() })} /></div>
          </div>
          <div><label className="label">Name</label><input className="input" required value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
            <div><label className="label">Phone</label><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Tax ID / BIN</label><input className="input" value={form.tax_id} onChange={(e) => setForm({ ...form, tax_id: e.target.value })} /></div>
            <div><label className="label">C&F Reg No.</label><input className="input" value={form.cnf_registration_no} onChange={(e) => setForm({ ...form, cnf_registration_no: e.target.value })} /></div>
          </div>
          <div><label className="label">Licence Expiry</label><input className="input" type="date" value={form.licence_expiry} onChange={(e) => setForm({ ...form, licence_expiry: e.target.value })} /></div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save Partner</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
