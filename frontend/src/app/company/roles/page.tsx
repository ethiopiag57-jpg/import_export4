"use client";
import React, { useEffect, useMemo, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface PermItem { id: string; code: string; module: string; action: string; description: string; }
interface RoleRow {
  id: string;
  name: string;
  code: string;
  description: string;
  department: string | null;
  department_name: string | null;
  permission_codes: string[];
  approval_limit: string | null;
  data_scope: string;
  is_active: boolean;
  employee_count: number;
  version: number;
}
interface DeptOption { id: string; name: string; }

const SCOPES = [
  { value: "company", label: "Company-wide" },
  { value: "branch", label: "Branch-level" },
  { value: "department", label: "Department-level" },
  { value: "warehouse", label: "Warehouse-level" },
  { value: "assigned", label: "Assigned Records Only" },
  { value: "own", label: "Created By User Only" },
];

export default function CompanyRolesPage() {
  const [tab, setTab] = useState<"roles" | "history">("roles");
  const [history, setHistory] = useState<{ id: string; action: string; actor_email: string; object_type: string; at: string; after?: Record<string, unknown> }[]>([]);
  const [roles, setRoles] = useState<RoleRow[]>([]);
  const [perms, setPerms] = useState<PermItem[]>([]);
  const [departments, setDepartments] = useState<DeptOption[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);
  const [editing, setEditing] = useState<RoleRow | null>(null);
  const [form, setForm] = useState({
    name: "", code: "", description: "", department: "", data_scope: "department",
    approval_limit: "", permission_codes: [] as string[], is_active: true,
  });

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<RoleRow>>("custom-roles"),
      api.get<PermItem[]>("permissions"),
      api.get<PagedResponse<DeptOption>>("company/departments").catch(() => ({ results: [] } as unknown as PagedResponse<DeptOption>)),
      api.get<{ id: string; action: string; actor_email: string; object_type: string; at: string; after?: Record<string, unknown> }[]>("custom-roles/history").catch(() => []),
    ])
      .then(([r, p, d, h]) => { setRoles(unwrapList(r)); setPerms(p); setDepartments(unwrapList(d)); setHistory(Array.isArray(h) ? h : []); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const groupedPerms = useMemo(() => {
    const map: Record<string, PermItem[]> = {};
    for (const p of perms) {
      map[p.module] = map[p.module] || [];
      map[p.module].push(p);
    }
    return map;
  }, [perms]);

  const togglePerm = (code: string) => {
    setForm((prev) => ({
      ...prev,
      permission_codes: prev.permission_codes.includes(code)
        ? prev.permission_codes.filter((c) => c !== code)
        : [...prev.permission_codes, code],
    }));
  };

  const toggleModuleAll = (moduleItems: PermItem[]) => {
    const codes = moduleItems.map((p) => p.code);
    const allSelected = codes.every((c) => form.permission_codes.includes(c));
    setForm((prev) => ({
      ...prev,
      permission_codes: allSelected
        ? prev.permission_codes.filter((c) => !codes.includes(c))
        : Array.from(new Set([...prev.permission_codes, ...codes])),
    }));
  };

  const roleAction = async (id: string, action: "duplicate" | "deactivate" | "activate", msg: string) => {
    setError("");
    try {
      await api.post(`custom-roles/${id}/${action}`);
      setSuccess(msg);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const openCreate = () => {
    setEditing(null);
    setForm({ name: "", code: "", description: "", department: "", data_scope: "department", approval_limit: "", permission_codes: [], is_active: true });
    setOpen(true);
  };

  const openEdit = (r: RoleRow) => {
    setEditing(r);
    setForm({
      name: r.name,
      code: r.code,
      description: r.description || "",
      department: r.department || "",
      data_scope: r.data_scope,
      approval_limit: r.approval_limit || "",
      permission_codes: r.permission_codes || [],
      is_active: r.is_active,
    });
    setOpen(true);
  };

  const saveRole = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const payload = {
      name: form.name,
      code: form.code,
      description: form.description,
      department: form.department || null,
      data_scope: form.data_scope,
      approval_limit: form.approval_limit || null,
      permission_codes: form.permission_codes,
      is_active: form.is_active,
    };
    try {
      if (editing) {
        await api.patch(`custom-roles/${editing.id}`, { ...payload, version: editing.version });
        setSuccess(`Role "${form.name}" updated.`);
      } else {
        await api.post("custom-roles", payload);
        setSuccess("Custom role created.");
      }
      setOpen(false);
      setEditing(null);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Roles & Permissions"
        subtitle="Create dynamic roles with module/action permissions, data access scope, and approval limits"
        actions={<button className="btn-primary" onClick={openCreate}>Create Role</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex gap-2">
        <button type="button" onClick={() => setTab("roles")} className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === "roles" ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}>
          Roles ({roles.length})
        </button>
        <button type="button" onClick={() => setTab("history")} className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === "history" ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}>
          Role Change History ({history.length})
        </button>
      </div>

      {loading ? <LoadingState /> : tab === "history" ? (
        history.length === 0 ? <EmptyState title="No role changes recorded yet" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Action</th><th>Actor</th><th>Time</th><th>Details</th></tr></thead>
              <tbody>
                {history.map((h) => (
                  <tr key={h.id}>
                    <td className="font-mono text-xs font-semibold">{h.action}</td>
                    <td className="text-xs">{h.actor_email || "system"}</td>
                    <td className="text-xs text-slate-500">{new Date(h.at).toLocaleString()}</td>
                    <td className="font-mono text-[11px] text-slate-500">{JSON.stringify(h.after || {})}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : roles.length === 0 ? (
        <EmptyState title="No custom roles yet" description="Define roles like Import Manager, Warehouse Officer, or Finance Approver." />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Role</th><th>Department</th><th>Data Scope</th><th>Approval Limit</th><th>Permissions</th><th>Employees</th><th>Status</th><th className="text-right">Actions</th></tr>
            </thead>
            <tbody>
              {roles.map((r) => (
                <tr key={r.id}>
                  <td>
                    <div className="font-semibold">{r.name}</div>
                    <div className="font-mono text-[11px] text-slate-400">{r.code}</div>
                  </td>
                  <td className="text-xs">{r.department_name || "All"}</td>
                  <td className="capitalize text-xs">{r.data_scope}</td>
                  <td className="text-xs">{r.approval_limit ?? "Unlimited"}</td>
                  <td className="text-xs">{r.permission_codes.length} assigned</td>
                  <td>{r.employee_count}</td>
                  <td><StatusBadge status={r.is_active ? "active" : "cancelled"} /></td>
                  <td className="space-x-1.5 text-right">
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => openEdit(r)}>Edit</button>
                    <button className="btn-secondary px-2.5 py-1 text-xs" onClick={() => roleAction(r.id, "duplicate", `Role "${r.name}" duplicated.`)}>Duplicate</button>
                    {r.is_active ? (
                      <button className="btn-secondary px-2.5 py-1 text-xs text-rose-600" onClick={() => roleAction(r.id, "deactivate", `Role "${r.name}" deactivated.`)}>Deactivate</button>
                    ) : (
                      <button className="btn-primary px-2.5 py-1 text-xs" onClick={() => roleAction(r.id, "activate", `Role "${r.name}" activated.`)}>Activate</button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title={editing ? `Edit Role — ${editing.name}` : "Create Dynamic Role"} onClose={() => setOpen(false)} wide>
        <form onSubmit={saveRole} className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div>
              <label className="label">Role Name</label>
              <input
                className="input"
                required
                value={form.name}
                onChange={(e) => {
                  const name = e.target.value;
                  const autoCode = editing
                    ? form.code
                    : name.trim().toLowerCase().replace(/[^a-z0-9\s_]/g, "").replace(/\s+/g, "_");
                  setForm({ ...form, name, code: autoCode });
                }}
                placeholder="Import Manager"
              />
            </div>
            <div><label className="label">Code (auto-generated)</label><input className="input font-mono" required disabled={Boolean(editing)} value={form.code} onChange={(e) => setForm({ ...form, code: e.target.value.toLowerCase().replace(/\s+/g, "_") })} placeholder="import_manager" /></div>
            <div>
              <label className="label">Department (optional)</label>
              <select className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                <option value="">All Departments</option>
                {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
              </select>
            </div>
            <div>
              <label className="label">Data Access Scope</label>
              <select className="input" value={form.data_scope} onChange={(e) => setForm({ ...form, data_scope: e.target.value })}>
                {SCOPES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
              </select>
            </div>
            <div><label className="label">Approval Limit (blank = unlimited)</label><input className="input" type="number" step="0.01" value={form.approval_limit} onChange={(e) => setForm({ ...form, approval_limit: e.target.value })} /></div>
            {editing && (
              <div className="flex items-end pb-2">
                <label className="inline-flex cursor-pointer items-center gap-2 text-sm">
                  <input type="checkbox" checked={form.is_active} onChange={(e) => setForm({ ...form, is_active: e.target.checked })} />
                  Role Active
                </label>
              </div>
            )}
          </div>
          <div><label className="label">Description</label><textarea className="input" rows={2} value={form.description} onChange={(e) => setForm({ ...form, description: e.target.value })} /></div>

          <div className="space-y-3">
            <label className="label">Module Permissions</label>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-2">
              {Object.entries(groupedPerms).map(([module, items]) => (
                <div key={module} className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <div className="mb-2 flex items-center justify-between">
                    <p className="text-xs font-semibold uppercase tracking-wider text-slate-500">{module}</p>
                    <button type="button" onClick={() => toggleModuleAll(items)} className="text-[10px] font-semibold text-brand-600 hover:underline">
                      {items.every((p) => form.permission_codes.includes(p.code)) ? "Clear" : "Select all"}
                    </button>
                  </div>
                  <div className="space-y-1.5">
                    {items.map((p) => (
                      <label key={p.code} className="flex cursor-pointer items-center gap-2 text-xs">
                        <input type="checkbox" checked={form.permission_codes.includes(p.code)} onChange={() => togglePerm(p.code)} />
                        <span className="font-mono">{p.code}</span>
                      </label>
                    ))}
                  </div>
                </div>
              ))}
            </div>
          </div>

          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">{editing ? "Save Changes" : "Create Role"}</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
