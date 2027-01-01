"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, PageHeader, Tabs } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface ContainerSpecRow {
  id: string;
  code: string;
  name: string;
  nominal_cbm: string;
  usable_cbm: string;
  max_payload_kg: string;
  door_width_cm: string;
  door_height_cm: string;
}
interface CbmResult { total_cbm: string; unit_cbm: string; total_net_kg: string; total_gross_kg: string; }
interface EstimateResult {
  containers_by_volume: number;
  containers_by_weight: number;
  estimated_containers: number;
  remaining_usable_cbm: string;
  remaining_payload_kg: string;
  volume_utilization_pct: string;
  weight_utilization_pct: string;
  warnings: string[];
  note: string;
}

export default function CargoCalculatorPage() {
  const [tab, setTab] = useState<"cbm" | "containers" | "catalogue">("cbm");
  const [specs, setSpecs] = useState<ContainerSpecRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  // CBM calculator state
  const [dimForm, setDimForm] = useState({ length: "60", width: "40", height: "50", dimension_unit: "cm", quantity: "100", net_weight: "10", gross_weight: "11", weight_unit: "kg" });
  const [cbmRes, setCbmRes] = useState<CbmResult | null>(null);

  // Container estimator state
  const [estForm, setEstForm] = useState({ total_cbm: "120", total_gross_kg: "35000", container_spec: "" });
  const [estRes, setEstRes] = useState<EstimateResult | null>(null);

  const loadSpecs = () => {
    setLoading(true);
    api
      .get<PagedResponse<ContainerSpecRow>>("container-specs")
      .then((d) => setSpecs(unwrapList(d)))
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(loadSpecs, []);

  const calcCbm = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const res = await api.post<CbmResult>("cargo/calculate-cbm", dimForm);
      setCbmRes(res);
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const estimate = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      const res = await api.post<EstimateResult>("cargo/estimate-containers", {
        total_cbm: estForm.total_cbm,
        total_gross_kg: estForm.total_gross_kg,
        container_spec: estForm.container_spec || undefined,
      });
      setEstRes(res);
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  const seedDefaults = async () => {
    setError("");
    try {
      const res = await api.post<{ created: number }>("container-specs/seed-defaults");
      setSuccess(`Seeded ${res.created} default container spec(s).`);
      loadSpecs();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Cargo & Container Engine"
        subtitle="Exact Decimal CBM calculator, volume/weight container estimator, and equipment specifications"
        actions={<button className="btn-secondary" onClick={seedDefaults}>Seed Default Containers</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <Tabs
        items={[
          { key: "cbm", label: "CBM & Weight Calculator" },
          { key: "containers", label: "Container Estimator" },
          { key: "catalogue", label: "Container Catalogue", count: specs.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {tab === "cbm" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <form onSubmit={calcCbm} className="card space-y-4 p-6">
            <div className="grid grid-cols-2 gap-4 sm:grid-cols-4">
              <div><label className="label">Length</label><input className="input" type="number" step="0.01" value={dimForm.length} onChange={(e) => setDimForm({ ...dimForm, length: e.target.value })} /></div>
              <div><label className="label">Width</label><input className="input" type="number" step="0.01" value={dimForm.width} onChange={(e) => setDimForm({ ...dimForm, width: e.target.value })} /></div>
              <div><label className="label">Height</label><input className="input" type="number" step="0.01" value={dimForm.height} onChange={(e) => setDimForm({ ...dimForm, height: e.target.value })} /></div>
              <div>
                <label className="label">Unit</label>
                <select className="input" value={dimForm.dimension_unit} onChange={(e) => setDimForm({ ...dimForm, dimension_unit: e.target.value })}>
                  <option value="cm">cm</option><option value="m">m</option><option value="mm">mm</option><option value="in">in</option>
                </select>
              </div>
              <div><label className="label">Quantity</label><input className="input" type="number" min={1} value={dimForm.quantity} onChange={(e) => setDimForm({ ...dimForm, quantity: e.target.value })} /></div>
              <div><label className="label">Net Wt / Unit</label><input className="input" type="number" step="0.01" value={dimForm.net_weight} onChange={(e) => setDimForm({ ...dimForm, net_weight: e.target.value })} /></div>
              <div><label className="label">Gross Wt / Unit</label><input className="input" type="number" step="0.01" value={dimForm.gross_weight} onChange={(e) => setDimForm({ ...dimForm, gross_weight: e.target.value })} /></div>
              <div>
                <label className="label">Weight Unit</label>
                <select className="input" value={dimForm.weight_unit} onChange={(e) => setDimForm({ ...dimForm, weight_unit: e.target.value })}>
                  <option value="kg">kg</option><option value="lb">lb</option><option value="t">tonne</option>
                </select>
              </div>
            </div>
            <button type="submit" className="btn-primary">Calculate CBM & Weights</button>
          </form>

          <div className="card p-6">
            <h2 className="text-sm font-semibold">Calculation Output</h2>
            {cbmRes ? (
              <dl className="mt-4 space-y-3 text-sm">
                <div className="flex justify-between"><dt className="text-slate-500">Total CBM</dt><dd className="text-xl font-bold text-brand-600">{Number(cbmRes.total_cbm).toFixed(4)} CBM</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Unit CBM</dt><dd className="font-mono">{cbmRes.unit_cbm}</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Total Net Weight</dt><dd className="font-semibold">{cbmRes.total_net_kg} kg</dd></div>
                <div className="flex justify-between"><dt className="text-slate-500">Total Gross Weight</dt><dd className="font-semibold">{cbmRes.total_gross_kg} kg</dd></div>
              </dl>
            ) : (
              <p className="mt-4 text-xs text-slate-400">Enter package dimensions and click Calculate.</p>
            )}
          </div>
        </div>
      ) : tab === "containers" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
          <form onSubmit={estimate} className="card space-y-4 p-6">
            <div><label className="label">Total Cargo Volume (CBM)</label><input className="input" type="number" step="0.01" value={estForm.total_cbm} onChange={(e) => setEstForm({ ...estForm, total_cbm: e.target.value })} /></div>
            <div><label className="label">Total Gross Weight (kg)</label><input className="input" type="number" step="0.01" value={estForm.total_gross_kg} onChange={(e) => setEstForm({ ...estForm, total_gross_kg: e.target.value })} /></div>
            <div>
              <label className="label">Container Spec (optional)</label>
              <select className="input" value={estForm.container_spec} onChange={(e) => setEstForm({ ...estForm, container_spec: e.target.value })}>
                <option value="">Default Planning (60 CBM / 25,000 kg)</option>
                {specs.map((s) => <option key={s.id} value={s.id}>{s.code} — {s.name} ({s.usable_cbm} CBM / {s.max_payload_kg} kg)</option>)}
              </select>
            </div>
            <button type="submit" className="btn-primary">Estimate Containers</button>
          </form>

          <div className="card p-6">
            <h2 className="text-sm font-semibold">Container Estimate</h2>
            {estRes ? (
              <div className="mt-4 space-y-3 text-sm">
                <div className="flex justify-between"><span className="text-slate-500">Required Containers</span><span className="text-2xl font-bold text-brand-600">{estRes.estimated_containers}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">By Volume / By Weight</span><span>{estRes.containers_by_volume} / {estRes.containers_by_weight}</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Volume / Weight Utilization</span><span>{estRes.volume_utilization_pct}% / {estRes.weight_utilization_pct}%</span></div>
                <div className="flex justify-between"><span className="text-slate-500">Remaining Usable CBM / Payload</span><span>{estRes.remaining_usable_cbm} CBM / {estRes.remaining_payload_kg} kg</span></div>
                {estRes.warnings.length > 0 && (
                  <div className="rounded-xl border border-amber-200 bg-amber-50 p-3 text-xs text-amber-800 dark:border-amber-900 dark:bg-amber-950/40 dark:text-amber-200">
                    <p className="font-semibold">Loading Warnings:</p>
                    <ul className="mt-1 list-disc pl-4">{estRes.warnings.map((w, i) => <li key={i}>{w}</li>)}</ul>
                  </div>
                )}
                <p className="text-[11px] text-slate-400">{estRes.note}</p>
              </div>
            ) : (
              <p className="mt-4 text-xs text-slate-400">Run an estimate to see volume, weight, utilization, and warnings.</p>
            )}
          </div>
        </div>
      ) : loading ? <LoadingState /> : specs.length === 0 ? (
        <EmptyState title="No container specs configured" description="Click 'Seed Default Containers' to load 20STD, 40STD, 40HC, and 45HC." />
      ) : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Code</th><th>Type</th><th>Nominal CBM</th><th>Usable CBM</th><th>Max Payload (kg)</th><th>Door (W × H cm)</th></tr></thead>
            <tbody>
              {specs.map((s) => (
                <tr key={s.id}>
                  <td className="font-mono text-xs font-semibold">{s.code}</td>
                  <td className="font-medium">{s.name}</td>
                  <td>{s.nominal_cbm}</td>
                  <td>{s.usable_cbm}</td>
                  <td>{s.max_payload_kg}</td>
                  <td className="text-xs">{s.door_width_cm} × {s.door_height_cm}</td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
