"use client";
import React, { useEffect, useState } from "react";
import { useParams } from "next/navigation";
import Link from "next/link";
import { ArrowLeft, Container, FileCheck2, Ship } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, LoadingState, PageHeader, ProgressStepper, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface ShipmentDetail {
  id: string;
  number: string;
  direction: string;
  mode: string;
  vessel_or_flight: string;
  port_of_loading: string;
  port_of_discharge: string;
  transit_corridor: string;
  bl_or_awb_number: string;
  etd: string | null;
  eta: string | null;
  status: string;
  timeline: { status: string; at: string; note?: string }[];
  containers: { id: string; container_no: string; seal_no: string; container_type: string }[];
}

const STEPS = ["planned", "booked", "cleared", "departed", "arrived", "delivered"];

export default function ShipmentDetailPage() {
  const params = useParams<{ id: string }>();
  const [shp, setShp] = useState<ShipmentDetail | null>(null);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  const load = () => {
    api
      .get<ShipmentDetail>(`shipments/${params.id}`)
      .then(setShp)
      .catch((e: ApiError) => setError(e.message));
  };

  useEffect(() => {
    if (params.id) load();
  }, [params.id]);

  const setStatus = async (status: string) => {
    try {
      await api.post(`shipments/${params.id}/status`, { status });
      setSuccess(`Status updated to ${status}.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const generateDocs = async () => {
    setError("");
    try {
      const res = await api.post<{ invoice_number: string; packing_list_number: string }>(`shipments/${params.id}/generate-documents`);
      setSuccess(`Generated Commercial Invoice ${res.invoice_number} and Packing List ${res.packing_list_number} without retyping.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title={shp ? `Shipment ${shp.number}` : "Shipment"}
        subtitle={shp ? `${shp.port_of_loading || "Origin"} → ${shp.port_of_discharge || "Destination"}` : undefined}
        actions={
          <div className="flex flex-wrap gap-2">
            <button className="btn-primary" onClick={generateDocs}>
              <FileCheck2 className="h-4 w-4" /> 1-Click Generate Invoice &amp; Packing List
            </button>
            <Link href="/shipments" className="btn-secondary"><ArrowLeft className="h-4 w-4" /> All Shipments</Link>
          </div>
        }
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />
      {!shp ? (
        <LoadingState />
      ) : (
        <div className="space-y-6">
          <div className="card space-y-5 p-6">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-sky-50 text-sky-600 dark:bg-sky-950/60">
                  <Ship className="h-5 w-5" />
                </div>
                <div>
                  <div className="flex items-center gap-2">
                    <span className="font-semibold">{shp.vessel_or_flight || "Vessel TBD"}</span>
                    <StatusBadge status={shp.status} />
                  </div>
                  <p className="text-xs text-slate-500">ETD {shp.etd || "—"} · ETA {shp.eta || "—"} · Corridor: {shp.transit_corridor || "Direct"}</p>
                </div>
              </div>
              <div className="flex flex-wrap gap-1.5">
                {["booked", "cleared", "departed", "arrived", "delivered"].map((st) => (
                  <button key={st} className="btn-secondary py-1.5 text-xs capitalize" onClick={() => setStatus(st)}>
                    Mark {st}
                  </button>
                ))}
              </div>
            </div>
            <div className="rounded-xl bg-slate-50 p-4 dark:bg-slate-800/50">
              <ProgressStepper steps={STEPS} current={shp.status} />
            </div>
          </div>

          <div className="grid gap-6 md:grid-cols-2">
            <div className="card p-6">
              <h2 className="mb-4 text-sm font-semibold">Milestone History</h2>
              <ol className="space-y-3 border-l-2 border-slate-200 pl-4 text-xs dark:border-slate-700">
                {shp.timeline.map((t, i) => (
                  <li key={i} className="relative">
                    <span className="absolute -left-[21px] top-1 h-2.5 w-2.5 rounded-full bg-brand-600 ring-4 ring-white dark:ring-slate-900" />
                    <p className="font-semibold capitalize text-slate-900 dark:text-white">{t.status}</p>
                    <p className="text-slate-500">{new Date(t.at).toLocaleString()}</p>
                  </li>
                ))}
              </ol>
            </div>
            <div className="card p-6">
              <div className="mb-4 flex items-center gap-2">
                <Container className="h-4 w-4 text-brand-600" />
                <h2 className="text-sm font-semibold">Containers ({shp.containers.length})</h2>
              </div>
              {shp.containers.length === 0 ? (
                <p className="text-xs text-slate-400">No containers recorded yet.</p>
              ) : (
                <div className="space-y-2">
                  {shp.containers.map((c) => (
                    <div key={c.id} className="flex items-center justify-between rounded-xl border border-slate-200 p-3 text-xs dark:border-slate-800">
                      <span className="font-mono font-semibold">{c.container_no} ({c.container_type})</span>
                      <span className="text-slate-500">Seal: {c.seal_no || "—"}</span>
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>
        </div>
      )}
    </AppShell>
  );
}
