"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface TicketRow {
  id: string;
  number: string;
  company_name: string;
  created_by_email: string;
  subject: string;
  priority: string;
  status: string;
  messages: { sender: string; role: string; message: string; at: string }[];
  created_at: string;
}

export default function PlatformSupportPage() {
  const [rows, setRows] = useState<TicketRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [selected, setSelected] = useState<TicketRow | null>(null);
  const [replyText, setReplyText] = useState("");

  const load = () => {
    setLoading(true);
    api
      .get<PagedResponse<TicketRow>>("platform/support-tickets")
      .then((d) => setRows(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(load, []);

  const sendReply = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!selected) return;
    setError("");
    try {
      const updated = await api.post<TicketRow>(`platform/support-tickets/${selected.id}/reply`, { message: replyText });
      setSelected(updated);
      setReplyText("");
      setSuccess("Reply sent.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const setStatus = async (id: string, status: string) => {
    setError("");
    try {
      await api.post(`platform/support-tickets/${id}/set-status`, { status });
      setSuccess(`Ticket marked ${status}.`);
      setSelected(null);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader title="Support Tickets" subtitle="Respond to tenant support requests and manage ticket resolution" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : rows.length === 0 ? <EmptyState title="No support tickets submitted" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Ticket</th><th>Company</th><th>Subject</th><th>Priority</th><th>Status</th><th className="text-right">Action</th></tr></thead>
            <tbody>
              {rows.map((t) => (
                <tr key={t.id}>
                  <td className="font-mono text-xs font-semibold">{t.number}</td>
                  <td>{t.company_name}</td>
                  <td className="font-medium">{t.subject}</td>
                  <td className="capitalize text-xs">{t.priority}</td>
                  <td><StatusBadge status={t.status} /></td>
                  <td className="text-right"><button className="btn-primary px-2.5 py-1 text-xs" onClick={() => setSelected(t)}>Open</button></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      <Modal open={Boolean(selected)} title={`${selected?.number || ""} — ${selected?.subject || ""}`} onClose={() => setSelected(null)} wide>
        {selected && (
          <div className="space-y-4">
            <div className="max-h-60 space-y-2 overflow-y-auto rounded-xl border border-slate-200 p-3 dark:border-slate-800">
              {selected.messages.map((m, i) => (
                <div key={i} className="rounded-lg bg-slate-50 p-2.5 text-xs dark:bg-slate-800">
                  <div className="flex justify-between font-semibold"><span>{m.sender} ({m.role})</span><span className="text-slate-400">{new Date(m.at).toLocaleString()}</span></div>
                  <p className="mt-1">{m.message}</p>
                </div>
              ))}
            </div>
            <form onSubmit={sendReply} className="space-y-3">
              <textarea className="input" rows={3} required placeholder="Write a response..." value={replyText} onChange={(e) => setReplyText(e.target.value)} />
              <div className="flex justify-between">
                <div className="space-x-2">
                  <button type="button" className="btn-secondary text-xs" onClick={() => setStatus(selected.id, "resolved")}>Mark Resolved</button>
                  <button type="button" className="btn-secondary text-xs" onClick={() => setStatus(selected.id, "closed")}>Close</button>
                </div>
                <button type="submit" className="btn-primary">Send Reply</button>
              </div>
            </form>
          </div>
        )}
      </Modal>
    </PlatformAdminShell>
  );
}
