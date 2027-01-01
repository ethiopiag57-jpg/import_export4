"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface BranchRow {
  id: string;
  code: string;
  name: string;
  address: string;
  phone: string;
  email: string;
  manager_email: string | null;
  department_count: number;
  status: string;
  version: number;
}

export default function CompanyBranchesPage() {
  const [rows, setRows] = useState<BranchRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", address: "", phone: "", email: "" });

  const load = () => {
    setLoading(true);
    api
      .get<PagedResponse<BranchRow>>("company/branches")
      .then((d) => setRows(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("company/branches", form);
      setSuccess("Branch created.");
      setOpen(false);
      setForm({ code: "", name: "", address: "", phone: "", email: "" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Branches"
        subtitle="Manage company branch offices, contact info, managers, and linked warehouses"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>New Branch</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : rows.length === 0 ? <EmptyState title="No branches yet" description="Create your head office or regional branches." /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Branch</th><th>Contact</th><th>Manager</th><th>Departments</th><th>Status</th></tr></thead>
            <tbody>
              {rows.map((b) => (
                <tr key={b.id}>
                  <td className="font-mono text-xs">{b.code}</td>
                  <td className="font-semibold">{b.name}<div className="text-xs font-normal text-slate-400">{b.address || "—"}</div></td>
                  <td className="text-xs">{b.phone || "—"}<div className="text-slate-400">{b.email || ""}</div></td>
                  <td className="text-xs">{b.manager_email || "Unassigned"}</td>
                  <td>{b.department_count}</td>
                  <td><StatusBadge status={b.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="Create Branch" onClose={() => setOpen(false)}>
        <form onSubmit={create} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Branch Name</label>
              <input
                className="input"
                required
                value={form.name}
                onChange={(e) => {
                  const name = e.target.value;
                  const auto = name.trim().replace(/[^a-zA-Z0-9\s]/g, "").split(/\s+/).filter(Boolean).map((w) => w.slice(0, 3)).join("").toUpperCase().slice(0, 8);
                  setForm({ ...form, name, code: auto });
                }}
                placeholder="Addis Ababa HQ"
              />
            </div>
            <div><label className="label">Code (auto-generated)</label><input className="input font-mono" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="HQ" /></div>
            <div><label className="label">Phone</label><input className="input" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
            <div><label className="label">Email</label><input className="input" type="email" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} /></div>
          </div>
          <div><label className="label">Address</label><textarea className="input" rows={2} value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Branch</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
