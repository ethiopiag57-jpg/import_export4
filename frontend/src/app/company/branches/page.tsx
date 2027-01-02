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
  manager: string | null;
  manager_email: string | null;
  department_count: number;
  status: string;
  version: number;
}
interface EmpOption { user_id: string; name: string; email: string; }

export default function CompanyBranchesPage() {
  const [rows, setRows] = useState<BranchRow[]>([]);
  const [employees, setEmployees] = useState<EmpOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<BranchRow | null>(null);
  const [form, setForm] = useState({ code: "", name: "", address: "", phone: "", manager: "", status: "active" });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<BranchRow>>("company/branches"),
      api.get<PagedResponse<EmpOption>>("employees").catch(() => ({ results: [] } as unknown as PagedResponse<EmpOption>)),
    ])
      .then(([b, e]) => {
        setRows(unwrapList(b));
        setEmployees(unwrapList(e));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const openCreate = () => {
    setEditing(null);
    setForm({ code: "", name: "", address: "", phone: "", manager: "", status: "active" });
    setOpen(true);
  };

  const openEdit = (b: BranchRow) => {
    setEditing(b);
    setForm({
      code: b.code,
      name: b.name,
      address: b.address || "",
      phone: b.phone || "",
      manager: b.manager || "",
      status: b.status || "active",
    });
    setOpen(true);
  };

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const payload = {
      code: form.code,
      name: form.name,
      address: form.address,
      phone: form.phone,
      manager: form.manager || null,
      status: form.status,
    };
    try {
      if (editing) {
        await api.patch(`company/branches/${editing.id}`, { ...payload, version: editing.version });
        setSuccess(`Branch "${form.name}" updated.`);
      } else {
        await api.post("company/branches", payload);
        setSuccess("Branch created.");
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
        title="Branches"
        subtitle="Manage company branch offices, phone numbers, addresses, managers, and status"
        actions={<button className="btn-primary" onClick={openCreate}>New Branch</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : rows.length === 0 ? <EmptyState title="No branches yet" description="Create your head office or regional branches." /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr>
                <th>Code</th>
                <th>Branch</th>
                <th>Phone</th>
                <th>Manager</th>
                <th>Departments</th>
                <th>Status</th>
                <th className="text-right">Action</th>
              </tr>
            </thead>
            <tbody>
              {rows.map((b) => (
                <tr key={b.id}>
                  <td className="font-mono text-xs font-semibold">{b.code}</td>
                  <td className="font-semibold">
                    {b.name}
                    <div className="text-xs font-normal text-slate-400">{b.address || "—"}</div>
                  </td>
                  <td className="text-xs">{b.phone || "—"}</td>
                  <td className="text-xs">{b.manager_email || "Unassigned"}</td>
                  <td>{b.department_count}</td>
                  <td><StatusBadge status={b.status} /></td>
                  <td className="text-right">
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => openEdit(b)}>Edit</button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title={editing ? `Edit Branch — ${editing.name}` : "Create Branch"} onClose={() => setOpen(false)}>
        <form onSubmit={save} autoComplete="off" className="space-y-4">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Branch Name *</label>
              <input
                className="input"
                required
                autoComplete="off"
                value={form.name}
                onChange={(e) => {
                  const name = e.target.value;
                  const auto = editing
                    ? form.code
                    : name.trim().replace(/[^a-zA-Z0-9\s_]/g, "").split(/[\s_]+/).filter(Boolean).map((w) => w.slice(0, 3)).join("").toUpperCase().slice(0, 8);
                  setForm({ ...form, name, code: auto });
                }}
                placeholder="Addis Ababa HQ"
              />
            </div>
            <div>
              <label className="label">Code (auto-generated) *</label>
              <input className="input font-mono" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="HQ" />
            </div>
            <div>
              <label className="label">Phone</label>
              <input className="input" autoComplete="off" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} placeholder="+251 11 000 0000" />
            </div>
            <div>
              <label className="label">Branch Manager</label>
              <select className="input" value={form.manager} onChange={(e) => setForm({ ...form, manager: e.target.value })}>
                <option value="">— Unassigned —</option>
                {employees.map((emp) => (
                  <option key={emp.user_id} value={emp.user_id}>{emp.name} ({emp.email})</option>
                ))}
              </select>
            </div>
            {editing && (
              <div>
                <label className="label">Status</label>
                <select className="input" value={form.status} onChange={(e) => setForm({ ...form, status: e.target.value })}>
                  <option value="active">Active</option>
                  <option value="inactive">Inactive</option>
                </select>
              </div>
            )}
          </div>
          <div>
            <label className="label">Address</label>
            <textarea className="input" rows={2} autoComplete="off" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Sub-city, street, building..." />
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">{editing ? "Save Changes" : "Create Branch"}</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
