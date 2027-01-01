"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, SlideOver, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";
import { TRADE_COUNTRIES } from "@/lib/companyOptions";

interface EmployeeRow {
  id: string;
  user_id: string;
  email: string;
  name: string;
  is_active: boolean;
  account_status?: string;
  employee_no: string;
  phone: string;
  alt_phone?: string;
  alt_email?: string;
  gender?: string;
  date_of_birth?: string | null;
  address?: string;
  city?: string;
  country?: string;
  employment_type?: string;
  probation_end_date?: string | null;
  branch: string | null;
  branch_name: string | null;
  department: string | null;
  department_name: string | null;
  job_title: string;
  employment_status: string;
  supervisor: string | null;
  supervisor_email: string | null;
  date_joined: string | null;
  roles: string[];
  role_names: string[];
  warehouses: string[];
  version: number;
}
interface InvitationRow {
  id: string;
  email: string;
  role: string;
  expires_at: string;
  accepted_at: string | null;
  created_at: string;
}
interface Option { id: string; name: string; }
interface AuditRow { id: string; action: string; object_type: string; at: string; }
interface EffectivePerms {
  employee_id: string;
  employee_name: string;
  base_role: string;
  active_roles: { id: string; name: string; code: string; data_scope: string }[];
  permission_codes: string[];
  data_scopes: string[];
  max_approval_limit: string | null;
  unlimited_approval: boolean;
  warehouses: { id: string; name: string; code: string }[];
}

export default function CompanyEmployeesPage() {
  const [tab, setTab] = useState<"employees" | "invitations">("employees");
  const [rows, setRows] = useState<EmployeeRow[]>([]);
  const [invitations, setInvitations] = useState<InvitationRow[]>([]);
  const [branches, setBranches] = useState<Option[]>([]);
  const [departments, setDepartments] = useState<Option[]>([]);
  const [roles, setRoles] = useState<Option[]>([]);
  const [warehouses, setWarehouses] = useState<Option[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const emptyForm = {
    name: "", email: "", password: "", employee_no: "", phone: "", alt_phone: "", alt_email: "",
    gender: "", date_of_birth: "", country: "ET", city: "", address: "",
    job_title: "", employment_type: "full_time", branch: "", department: "", supervisor: "",
    date_joined: "", probation_end_date: "", employment_status: "active",
    roles: [] as string[], warehouses: [] as string[], version: 1,
  };

  const [open, setOpen] = useState(false);
  const [editEmp, setEditEmp] = useState<EmployeeRow | null>(null);
  const [form, setForm] = useState(emptyForm);

  const [inviteOpen, setInviteOpen] = useState(false);
  const [inviteForm, setInviteForm] = useState({ email: "", role: "merchandiser" });
  const [search, setSearch] = useState("");
  const [statusFilter, setStatusFilter] = useState("all");

  const [activityEmp, setActivityEmp] = useState<EmployeeRow | null>(null);
  const [activityLogs, setActivityLogs] = useState<AuditRow[]>([]);
  const [detailTab, setDetailTab] = useState<"activity" | "permissions">("activity");
  const [effPerms, setEffPerms] = useState<EffectivePerms | null>(null);

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<EmployeeRow>>("employees"),
      api.get<PagedResponse<InvitationRow>>("invitations").catch(() => ({ results: [] } as unknown as PagedResponse<InvitationRow>)),
      api.get<PagedResponse<Option>>("company/branches").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
      api.get<PagedResponse<Option>>("company/departments").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
      api.get<PagedResponse<Option>>("custom-roles").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
      api.get<PagedResponse<Option>>("warehouses").catch(() => ({ results: [] } as unknown as PagedResponse<Option>)),
    ])
      .then(([e, inv, b, d, r, w]) => {
        setRows(unwrapList(e));
        setInvitations(unwrapList(inv));
        setBranches(unwrapList(b));
        setDepartments(unwrapList(d));
        setRoles(unwrapList(r));
        setWarehouses(unwrapList(w));
      })
      .catch((err: ApiError) => setError(err.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const openCreate = () => {
    setEditEmp(null);
    const existingNums = rows
      .map((r) => {
        const m = (r.employee_no || "").match(/(\d+)$/);
        return m ? parseInt(m[1], 10) : 0;
      });
    const nextNum = (existingNums.length ? Math.max(...existingNums) : 0) + 1;
    const autoEmpNo = `EMP-${String(nextNum).padStart(3, "0")}`;
    setForm({
      ...emptyForm,
      employee_no: autoEmpNo,
      password: "ChangeMe!2027",
    });
    setOpen(true);
  };

  const openEdit = (emp: EmployeeRow) => {
    setEditEmp(emp);
    setForm({
      name: emp.name || "",
      email: emp.email || "",
      password: "",
      employee_no: emp.employee_no || "",
      phone: emp.phone || "",
      alt_phone: emp.alt_phone || "",
      alt_email: emp.alt_email || "",
      gender: emp.gender || "",
      date_of_birth: emp.date_of_birth || "",
      country: emp.country || "ET",
      city: emp.city || "",
      address: emp.address || "",
      job_title: emp.job_title || "",
      employment_type: emp.employment_type || "full_time",
      branch: emp.branch || "",
      department: emp.department || "",
      supervisor: emp.supervisor || "",
      date_joined: emp.date_joined || "",
      probation_end_date: emp.probation_end_date || "",
      employment_status: emp.employment_status || "active",
      roles: emp.roles || [],
      warehouses: emp.warehouses || [],
      version: emp.version,
    });
    setOpen(true);
  };

  const saveEmployee = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    const common = {
      employee_no: form.employee_no,
      phone: form.phone,
      alt_phone: form.alt_phone,
      alt_email: form.alt_email,
      gender: form.gender,
      date_of_birth: form.date_of_birth || null,
      country: form.country,
      city: form.city,
      address: form.address,
      job_title: form.job_title,
      employment_type: form.employment_type,
      branch: form.branch || null,
      department: form.department || null,
      supervisor: form.supervisor || null,
      date_joined: form.date_joined || null,
      probation_end_date: form.probation_end_date || null,
      roles: form.roles,
      warehouses: form.warehouses,
    };
    try {
      if (editEmp) {
        await api.patch(`employees/${editEmp.id}`, {
          ...common,
          employment_status: form.employment_status,
          version: form.version,
        });
        setSuccess(`Updated ${editEmp.name}.`);
      } else {
        await api.post("employees", {
          ...common,
          name: form.name,
          email: form.email,
          password: form.password,
        });
        setSuccess("Employee account created.");
      }
      setOpen(false);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const toggleArr = (field: "roles" | "warehouses", id: string) => {
    setForm((prev) => ({
      ...prev,
      [field]: prev[field].includes(id) ? prev[field].filter((x) => x !== id) : [...prev[field], id],
    }));
  };

  const runAction = async (id: string, action: string, label: string) => {
    setError("");
    try {
      await api.post(`employees/${id}/${action}`);
      setSuccess(label);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const sendInvite = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("invitations", inviteForm);
      setSuccess(`Invitation sent to ${inviteForm.email}.`);
      setInviteOpen(false);
      setInviteForm({ email: "", role: "merchandiser" });
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const revokeInvite = async (id: string) => {
    setError("");
    try {
      await api.del(`invitations/${id}`);
      setSuccess("Invitation revoked.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const openActivity = async (emp: EmployeeRow, initialTab: "activity" | "permissions" = "activity") => {
    setActivityEmp(emp);
    setDetailTab(initialTab);
    try {
      const [logs, perms] = await Promise.all([
        api.get<AuditRow[]>(`employees/${emp.id}/activity`).catch(() => [] as AuditRow[]),
        api.get<EffectivePerms>(`employees/${emp.id}/effective-permissions`).catch(() => null),
      ]);
      setActivityLogs(Array.isArray(logs) ? logs : []);
      setEffPerms(perms);
    } catch {
      setActivityLogs([]);
      setEffPerms(null);
    }
  };

  const filtered = rows.filter((emp) => {
    const matchStatus = statusFilter === "all" || emp.employment_status === statusFilter;
    const q = search.trim().toLowerCase();
    const matchQ =
      !q ||
      emp.name.toLowerCase().includes(q) ||
      emp.email.toLowerCase().includes(q) ||
      (emp.employee_no || "").toLowerCase().includes(q) ||
      (emp.job_title || "").toLowerCase().includes(q);
    return matchStatus && matchQ;
  });

  const inviteStatus = (inv: InvitationRow) => {
    if (inv.accepted_at) return "accepted";
    if (new Date(inv.expires_at).getTime() < Date.now()) return "expired";
    return "pending";
  };

  return (
    <AppShell>
      <PageHeader
        title="Employees & Invitations"
        subtitle="Extended employee profiles, warehouses, dynamic roles, invitations, and account security"
        actions={
          <div className="flex flex-wrap gap-2">
            <a className="btn-secondary" href="/api/v1/employees/export-csv" target="_blank" rel="noreferrer">Export CSV</a>
            <button className="btn-secondary" onClick={() => setInviteOpen(true)}>Invite by Email</button>
            <button className="btn-primary" onClick={openCreate}>Add Employee</button>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
        <div className="flex gap-2">
          <button type="button" onClick={() => setTab("employees")} className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === "employees" ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}>
            Employees ({rows.length})
          </button>
          <button type="button" onClick={() => setTab("invitations")} className={`rounded-xl px-4 py-2 text-xs font-semibold ${tab === "invitations" ? "bg-brand-600 text-white" : "bg-white text-slate-600 ring-1 ring-slate-200 dark:bg-slate-900 dark:text-slate-300 dark:ring-slate-700"}`}>
            Invitations ({invitations.length})
          </button>
        </div>

        {tab === "employees" && (
          <div className="flex flex-wrap gap-2">
            <input className="input w-64" placeholder="Search name, email, ID..." value={search} onChange={(e) => setSearch(e.target.value)} />
            <select className="input w-40" value={statusFilter} onChange={(e) => setStatusFilter(e.target.value)}>
              <option value="all">All Statuses</option>
              <option value="active">Active</option>
              <option value="on_leave">On Leave</option>
              <option value="suspended">Suspended</option>
              <option value="terminated">Terminated</option>
            </select>
          </div>
        )}
      </div>

      {loading ? <LoadingState /> : tab === "invitations" ? (
        invitations.length === 0 ? <EmptyState title="No invitations sent yet" description="Use 'Invite by Email' to invite an employee with a single-use expiring token." /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Email</th><th>Base Role</th><th>Status</th><th>Expires</th><th className="text-right">Action</th></tr></thead>
              <tbody>
                {invitations.map((inv) => {
                  const st = inviteStatus(inv);
                  return (
                    <tr key={inv.id}>
                      <td className="font-semibold">{inv.email}</td>
                      <td className="text-xs capitalize">{inv.role.replace(/_/g, " ")}</td>
                      <td><StatusBadge status={st} /></td>
                      <td className="text-xs text-slate-500">{new Date(inv.expires_at).toLocaleString()}</td>
                      <td className="text-right">
                        {st === "pending" && (
                          <button className="btn-secondary px-2.5 py-1 text-xs text-rose-600" onClick={() => revokeInvite(inv.id)}>Revoke</button>
                        )}
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )
      ) : filtered.length === 0 ? (
        <EmptyState title="No employees match your filter" description="Add your first employee account or adjust your search." />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead>
              <tr><th>Employee</th><th>ID / Title</th><th>Branch / Dept</th><th>Roles</th><th>Employment</th><th>Account</th><th className="text-right">Actions</th></tr>
            </thead>
            <tbody>
              {filtered.map((emp) => (
                <tr key={emp.id}>
                  <td>
                    <div className="font-semibold">{emp.name}</div>
                    <div className="text-xs text-slate-400">{emp.email}</div>
                  </td>
                  <td className="text-xs">
                    <div className="font-mono">{emp.employee_no || "—"}</div>
                    <div className="text-slate-500">{emp.job_title || "—"}</div>
                  </td>
                  <td className="text-xs">
                    <div>{emp.branch_name || "—"}</div>
                    <div className="text-slate-400">{emp.department_name || "—"}</div>
                  </td>
                  <td className="text-xs">{emp.role_names.length ? emp.role_names.join(", ") : "None"}</td>
                  <td><StatusBadge status={emp.employment_status} /></td>
                  <td><StatusBadge status={emp.account_status || (emp.is_active ? "active" : "deactivated")} /></td>
                  <td className="space-x-1 whitespace-nowrap text-right text-xs">
                    <button className="btn-secondary px-2 py-1 text-xs" onClick={() => openEdit(emp)}>Edit</button>
                    <button className="btn-secondary px-2 py-1 text-xs" onClick={() => openActivity(emp, "permissions")}>Perms</button>
                    <button className="btn-secondary px-2 py-1 text-xs" onClick={() => openActivity(emp, "activity")}>Activity</button>
                    <button className="btn-secondary px-2 py-1 text-xs" onClick={() => runAction(emp.id, "reset-password", "Password reset initiated.")}>Reset PW</button>
                    {emp.is_active ? (
                      <>
                        <button className="btn-secondary px-2 py-1 text-xs text-amber-600" onClick={() => runAction(emp.id, "suspend", "Employee suspended and sessions revoked.")}>Suspend</button>
                        <button className="btn-secondary px-2 py-1 text-xs text-rose-600" onClick={() => runAction(emp.id, "deactivate", "Employee deactivated.")}>Deactivate</button>
                      </>
                    ) : (
                      <>
                        <button className="btn-secondary px-2 py-1 text-xs text-emerald-600" onClick={() => runAction(emp.id, "unlock", "Employee account unlocked.")}>Unlock</button>
                        <button className="btn-primary px-2 py-1 text-xs" onClick={() => runAction(emp.id, "activate", "Employee activated.")}>Activate</button>
                      </>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={open} title={editEmp ? `Edit Employee — ${editEmp.name}` : "Add Employee"} onClose={() => setOpen(false)} wide>
        <form onSubmit={saveEmployee} autoComplete="off" className="max-h-[75vh] space-y-5 overflow-y-auto pr-1">
          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Personal &amp; Contact Information</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              {!editEmp && (
                <>
                  <div><label className="label">Full Name *</label><input className="input" required autoComplete="off" value={form.name} onChange={(e) => setForm({ ...form, name: e.target.value })} placeholder="Full legal name" /></div>
                  <div><label className="label">Work Email *</label><input className="input" type="email" required autoComplete="off" value={form.email} onChange={(e) => setForm({ ...form, email: e.target.value })} placeholder="employee@company.com" /></div>
                  <div>
                    <label className="label">Initial Password *</label>
                    <input className="input" type="password" required minLength={10} autoComplete="new-password" value={form.password} onChange={(e) => setForm({ ...form, password: e.target.value })} placeholder="Min 10 characters" />
                    <p className="mt-0.5 text-[10px] text-slate-400">Pre-filled: <span className="font-mono">ChangeMe!2027</span> (min 10 chars)</p>
                  </div>
                </>
              )}
              <div><label className="label">Employee No. (auto)</label><input className="input font-mono" value={form.employee_no} onChange={(e) => setForm({ ...form, employee_no: e.target.value })} placeholder="EMP-001" /></div>
              <div><label className="label">Phone</label><input className="input" autoComplete="off" value={form.phone} onChange={(e) => setForm({ ...form, phone: e.target.value })} /></div>
              <div><label className="label">Alt. Phone</label><input className="input" autoComplete="off" value={form.alt_phone} onChange={(e) => setForm({ ...form, alt_phone: e.target.value })} /></div>
              <div><label className="label">Alt. Email</label><input className="input" type="email" autoComplete="off" value={form.alt_email} onChange={(e) => setForm({ ...form, alt_email: e.target.value })} /></div>
              <div>
                <label className="label">Gender</label>
                <select className="input" value={form.gender} onChange={(e) => setForm({ ...form, gender: e.target.value })}>
                  <option value="">— Select —</option>
                  <option value="male">Male</option>
                  <option value="female">Female</option>
                  <option value="other">Other</option>
                </select>
              </div>
              <div><label className="label">Date of Birth</label><input className="input" type="date" value={form.date_of_birth} onChange={(e) => setForm({ ...form, date_of_birth: e.target.value })} /></div>
              <div>
                <label className="label">Country</label>
                <select className="input" value={form.country} onChange={(e) => setForm({ ...form, country: e.target.value })}>
                  {TRADE_COUNTRIES.map((c) => <option key={c.code} value={c.code}>{c.code} — {c.name}</option>)}
                </select>
              </div>
              <div><label className="label">City</label><input className="input" autoComplete="off" value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} /></div>
              <div><label className="label">Residential Address</label><input className="input" autoComplete="street-address" value={form.address} onChange={(e) => setForm({ ...form, address: e.target.value })} placeholder="Sub-city, street, house no." /></div>
            </div>
          </div>

          <div>
            <p className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Employment &amp; Organization</p>
            <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
              <div><label className="label">Job Title</label><input className="input" value={form.job_title} onChange={(e) => setForm({ ...form, job_title: e.target.value })} /></div>
              <div>
                <label className="label">Employment Type</label>
                <select className="input" value={form.employment_type} onChange={(e) => setForm({ ...form, employment_type: e.target.value })}>
                  <option value="full_time">Full-Time</option>
                  <option value="part_time">Part-Time</option>
                  <option value="contract">Contract</option>
                  <option value="temporary">Temporary</option>
                </select>
              </div>
              {editEmp && (
                <div>
                  <label className="label">Employment Status</label>
                  <select className="input" value={form.employment_status} onChange={(e) => setForm({ ...form, employment_status: e.target.value })}>
                    <option value="active">Active</option>
                    <option value="on_leave">On Leave</option>
                    <option value="suspended">Suspended</option>
                    <option value="terminated">Terminated</option>
                  </select>
                </div>
              )}
              <div>
                <label className="label">Branch</label>
                <select className="input" value={form.branch} onChange={(e) => setForm({ ...form, branch: e.target.value })}>
                  <option value="">— None —</option>
                  {branches.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Department</label>
                <select className="input" value={form.department} onChange={(e) => setForm({ ...form, department: e.target.value })}>
                  <option value="">— None —</option>
                  {departments.map((d) => <option key={d.id} value={d.id}>{d.name}</option>)}
                </select>
              </div>
              <div>
                <label className="label">Supervisor</label>
                <select className="input" value={form.supervisor} onChange={(e) => setForm({ ...form, supervisor: e.target.value })}>
                  <option value="">— None —</option>
                  {rows.map((emp) => <option key={emp.user_id} value={emp.user_id}>{emp.name} ({emp.email})</option>)}
                </select>
              </div>
              <div><label className="label">Joining Date</label><input className="input" type="date" value={form.date_joined} onChange={(e) => setForm({ ...form, date_joined: e.target.value })} /></div>
              <div><label className="label">Probation End Date</label><input className="input" type="date" value={form.probation_end_date} onChange={(e) => setForm({ ...form, probation_end_date: e.target.value })} /></div>
            </div>
          </div>

          {roles.length > 0 && (
            <div>
              <label className="label">Assign Dynamic Roles</label>
              <div className="flex flex-wrap gap-2">
                {roles.map((r) => (
                  <label key={r.id} className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-700">
                    <input type="checkbox" checked={form.roles.includes(r.id)} onChange={() => toggleArr("roles", r.id)} />
                    {r.name}
                  </label>
                ))}
              </div>
            </div>
          )}

          {warehouses.length > 0 && (
            <div>
              <label className="label">Assigned Warehouses (Scope Restriction)</label>
              <div className="flex flex-wrap gap-2">
                {warehouses.map((w) => (
                  <label key={w.id} className="inline-flex cursor-pointer items-center gap-1.5 rounded-lg border border-slate-200 px-3 py-1.5 text-xs dark:border-slate-700">
                    <input type="checkbox" checked={form.warehouses.includes(w.id)} onChange={() => toggleArr("warehouses", w.id)} />
                    {w.name}
                  </label>
                ))}
              </div>
            </div>
          )}

          <div className="flex justify-end gap-2 border-t border-slate-200 pt-3 dark:border-slate-800">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">{editEmp ? "Save Changes" : "Create Employee"}</button>
          </div>
        </form>
      </Modal>

      <Modal open={inviteOpen} title="Invite Employee by Email" onClose={() => setInviteOpen(false)}>
        <form onSubmit={sendInvite} className="space-y-4">
          <div><label className="label">Employee Email</label><input className="input" type="email" required value={inviteForm.email} onChange={(e) => setInviteForm({ ...inviteForm, email: e.target.value })} placeholder="officer@company.com" /></div>
          <div>
            <label className="label">Base Role</label>
            <select className="input" value={inviteForm.role} onChange={(e) => setInviteForm({ ...inviteForm, role: e.target.value })}>
              <option value="company_admin">Company Admin</option>
              <option value="export_manager">Export Manager</option>
              <option value="merchandiser">Merchandiser</option>
              <option value="import_officer">Import Officer</option>
              <option value="documentation_officer">Documentation Officer</option>
              <option value="accounts_officer">Accounts Officer</option>
              <option value="tender_officer">Tender Officer</option>
              <option value="viewer">Viewer / Auditor</option>
            </select>
          </div>
          <div className="flex justify-end gap-2">
            <button type="button" className="btn-secondary" onClick={() => setInviteOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Send Invitation</button>
          </div>
        </form>
      </Modal>

      <SlideOver open={Boolean(activityEmp)} title={activityEmp?.name || ""} subtitle={activityEmp?.email} onClose={() => setActivityEmp(null)}>
        <div className="space-y-4">
          <div className="flex gap-1.5 border-b border-slate-200 pb-2 dark:border-slate-800">
            <button type="button" onClick={() => setDetailTab("activity")} className={`rounded-lg px-3 py-1 text-xs font-medium ${detailTab === "activity" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>
              Activity ({activityLogs.length})
            </button>
            <button type="button" onClick={() => setDetailTab("permissions")} className={`rounded-lg px-3 py-1 text-xs font-medium ${detailTab === "permissions" ? "bg-brand-600 text-white" : "bg-slate-100 text-slate-600 dark:bg-slate-800 dark:text-slate-300"}`}>
              Effective Permissions ({effPerms?.permission_codes.length || 0})
            </button>
          </div>

          {detailTab === "activity" ? (
            activityLogs.length === 0 ? (
              <p className="text-sm text-slate-400">No recent audit activity recorded for this employee.</p>
            ) : (
              <div className="space-y-2.5">
                {activityLogs.map((l) => (
                  <div key={l.id} className="rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                    <div className="flex justify-between font-medium">
                      <span className="font-mono">{l.action}</span>
                      <span className="text-slate-400">{new Date(l.at).toLocaleString()}</span>
                    </div>
                    <p className="mt-1 text-slate-500">{l.object_type}</p>
                  </div>
                ))}
              </div>
            )
          ) : effPerms ? (
            <div className="space-y-4 text-xs">
              <div className="grid grid-cols-2 gap-3">
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="text-[10px] font-semibold uppercase text-slate-400">Base Role</p>
                  <p className="mt-1 font-semibold capitalize">{(effPerms.base_role || "").replace(/_/g, " ")}</p>
                </div>
                <div className="rounded-xl border border-slate-200 p-3 dark:border-slate-800">
                  <p className="text-[10px] font-semibold uppercase text-slate-400">Approval Limit</p>
                  <p className="mt-1 font-semibold">{effPerms.unlimited_approval ? "Unlimited" : effPerms.max_approval_limit || "Role default"}</p>
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-[10px] font-semibold uppercase text-slate-400">Data Scopes</p>
                <div className="flex flex-wrap gap-1.5">
                  {effPerms.data_scopes.length ? effPerms.data_scopes.map((s) => (
                    <span key={s} className="rounded-md bg-indigo-50 px-2 py-0.5 font-medium capitalize text-indigo-700 dark:bg-indigo-950/40 dark:text-indigo-300">{s}</span>
                  )) : <span className="text-slate-400">None assigned</span>}
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-[10px] font-semibold uppercase text-slate-400">Assigned Warehouses</p>
                <div className="flex flex-wrap gap-1.5">
                  {effPerms.warehouses?.length ? effPerms.warehouses.map((w) => (
                    <span key={w.id} className="rounded-md bg-emerald-50 px-2 py-0.5 font-medium text-emerald-700 dark:bg-emerald-950/40 dark:text-emerald-300">{w.name} ({w.code})</span>
                  )) : <span className="text-slate-400">All / Unrestricted</span>}
                </div>
              </div>
              <div>
                <p className="mb-1.5 text-[10px] font-semibold uppercase text-slate-400">Effective Permission Codes</p>
                {effPerms.permission_codes.length ? (
                  <div className="flex flex-wrap gap-1.5">
                    {effPerms.permission_codes.map((code) => (
                      <span key={code} className="rounded-md bg-slate-100 px-2 py-0.5 font-mono text-[11px] dark:bg-slate-800">{code}</span>
                    ))}
                  </div>
                ) : <p className="text-slate-400">No custom dynamic permissions assigned.</p>}
              </div>
            </div>
          ) : (
            <p className="text-sm text-slate-400">Could not load effective permissions.</p>
          )}
        </div>
      </SlideOver>
    </AppShell>
  );
}
