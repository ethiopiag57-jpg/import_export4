"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface DeptRow {
  id: string;
  code: string;
  name: string;
  description: string;
  branch_name: string | null;
  manager_email: string | null;
  status: string;
}
interface BranchOption { id: string; name: string; }

export default function CompanyDepartmentsPage() {
  const [rows, setRows] = useState<DeptRow[]>([]);
  const [branches, setBranches] = useState<BranchOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ code: "", name: "", branch: "", description: "" });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<DeptRow>>("company/departments"),
      api.get<PagedResponse<BranchOption>>("company/branches").catch(() => ({ results: [] } as unknown as PagedResponse<BranchOption>)),
    ])
      .then(([d, b]) => { setRows(unwrapList(d)); setBranches(unwrapList(b)); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("company/departments", { ...form, branch: form.branch || null });
      setSuccess("Department created.");
      setOpen(false);
      setForm({ code: "", name: "", branch: "", description: "" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Departments"
        subtitle="Organize teams across Import, Export, Procurement, Sales, Finance, Logistics, Warehouse, and HR"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}>New Department</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : rows.length === 0 ? <EmptyState title="No departments yet" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Department</th><th>Branch</th><th>Manager</th><th>Status</th></tr></thead>
            <tbody>
              {rows.map((d) => (
                <tr key={d.id}>
                  <td className="font-mono text-xs">{d.code}</td>
                  <td className="font-semibold">{d.name}<div className="text-xs font-normal text-slate-400">{d.description || "—"}</div></td>
                  <td className="text-xs">{d.branch_name || "All branches"}</td>
                  <td className="text-xs">{d.manager_email || "Unassigned"}</td>
                  <td><StatusBadge status={d.status} /></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title="Create Department" onClose={() => setOpen(false)}>
        <form onSubmit={create} className="space-y-4">
          <div className="grid grid-cols-2 gap-4">
            <div>
              <label className="label">Name</label>
              <input
                className="input"
                required
                value={form.name}
                onChange={(e) => {
                  const name = e.target.value;
                  const auto = name.trim().replace(/[^a-zA-Z0-9]/g, "").toUpperCase().slice(0, 6);
                  setForm({ ...form, name, code: auto });
                }}
                placeholder="Export"
              />
            </div>
            <div><label className="label">Code (auto-generated)</label><input className="input font-mono" required value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toUpperCase() })} placeholder="EXP" /></div>
          </div>
          <div>
            <label className="label">Branch (optional)</label>
            <select className="input" value={form.branch} onChange={(e) => setForm({ ...form, branch: e.target.value })}>
              <option value="">All branches</option>
              {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </div>
          <div><label className="label">Description</label><textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Create Department</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
