"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { Plus } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface Shipment {
  id: string;
  number: string;
  direction: string;
  mode: string;
  port_of_loading: string;
  port_of_discharge: string;
  etd: string | null;
  eta: string | null;
  status: string;
  is_delayed: boolean;
}

export default function ShipmentsPage() {
  const [items, setItems] = useState<Shipment[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [open, setOpen] = useState(false);
  const [form, setForm] = useState({ direction: "export", mode: "sea_fcl", port_of_loading: "Djibouti", port_of_discharge: "", vessel_or_flight: "", etd: "", eta: "" });

  const load = () => {
    setLoading(true);
    api
      .get<PagedResponse<Shipment>>("shipments")
      .then((d) => setItems(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    try {
      await api.post("shipments", { ...form, etd: form.etd || null, eta: form.eta || null });
      setOpen(false);
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Shipments & Customs"
        subtitle="Vessel planning, containers, timeline, commercial invoices, and packing lists"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Plan Shipment</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState title="No shipments yet" />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Number</th><th>Direction</th><th>Mode</th><th>Route</th><th>ETD / ETA</th><th>Status</th><th></th></tr></thead>
            <tbody>
              {items.map((s) => (
                <tr key={s.id}>
                  <td className="font-mono text-xs font-semibold">
                    {s.number}
                    {s.is_delayed && <span className="ml-2 rounded bg-red-100 px-1.5 py-0.5 text-[10px] text-red-700">Delayed</span>}
                  </td>
                  <td className="capitalize">{s.direction}</td>
                  <td className="uppercase text-xs">{s.mode.replace("_", " ")}</td>
                  <td className="text-xs">{s.port_of_loading || "—"} → {s.port_of_discharge || "—"}</td>
                  <td className="text-xs">{s.etd || "—"} / {s.eta || "—"}</td>
                  <td><StatusBadge status={s.status} /></td>
                  <td><Link className="text-xs font-medium text-brand-600 hover:underline" href={`/shipments/${s.id}`}>View</Link></td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
      <Modal open={open} title="Plan Shipment" onClose={() => setOpen(false)}>
        <form onSubmit={create} className="space-y-3">
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Direction</label><select className="input" value={form.direction} onChange={(e) => setForm({ ...form, direction: e.target.value })}><option value="export">Export</option><option value="import">Import</option></select></div>
            <div><label className="label">Mode</label><select className="input" value={form.mode} onChange={(e) => setForm({ ...form, mode: e.target.value })}><option value="sea_fcl">Sea FCL</option><option value="sea_lcl">Sea LCL</option><option value="air">Air</option><option value="road">Road</option></select></div>
          </div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">Port of Loading</label><input className="input" value={form.port_of_loading} onChange={(e) => setForm({ ...form, port_of_loading: e.target.value })} /></div>
            <div><label className="label">Port of Discharge</label><input className="input" value={form.port_of_discharge} onChange={(e) => setForm({ ...form, port_of_discharge: e.target.value })} /></div>
          </div>
          <div><label className="label">Vessel / Flight</label><input className="input" value={form.vessel_or_flight} onChange={(e) => setForm({ ...form, vessel_or_flight: e.target.value })} /></div>
          <div className="grid grid-cols-2 gap-3">
            <div><label className="label">ETD</label><input className="input" type="date" value={form.etd} onChange={(e) => setForm({ ...form, etd: e.target.value })} /></div>
            <div><label className="label">ETA</label><input className="input" type="date" value={form.eta} onChange={(e) => setForm({ ...form, eta: e.target.value })} /></div>
          </div>
          <div className="flex justify-end gap-2 pt-2">
            <button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button>
            <button type="submit" className="btn-primary">Save</button>
          </div>
        </form>
      </Modal>
    </AppShell>
  );
}
