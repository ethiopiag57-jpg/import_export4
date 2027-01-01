"use client";
import React, { useEffect, useState } from "react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, PageHeader, StatusBadge, Tabs } from "@/components/ui";
import { api, ApiError, PagedResponse, unwrapList } from "@/lib/api";

interface WagonRow { id: string; code: string; name: string; operator: string; payload_kg: string; usable_cbm: string; is_available: boolean; }
interface VehicleRow { id: string; registration_no: string; vehicle_type: string; driver_name: string; payload_kg: string; current_location: string; is_available: boolean; }
interface LegRow { id: string; shipment_number: string; sequence: number; mode: string; provider: string; origin: string; destination: string; cost: string; currency: string; status: string; }

export default function LogisticsPage() {
  const [tab, setTab] = useState<"calculators" | "wagons" | "fleet" | "legs">("calculators");
  const [wagons, setWagons] = useState<WagonRow[]>([]);
  const [vehicles, setVehicles] = useState<VehicleRow[]>([]);
  const [legs, setLegs] = useState<LegRow[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");

  const [air, setAir] = useState({ length_cm: "60", width_cm: "40", height_cm: "50", quantity: "10", divisor: "6000", gross_weight_kg: "150", rate_per_kg: "4.50", surcharges: "120" });
  const [airRes, setAirRes] = useState<{ volumetric_weight_kg: string; chargeable_weight_kg: string; estimated_freight: string } | null>(null);

  const [rail, setRail] = useState({ cargo_weight_kg: "120000", cargo_cbm: "140", wagon_payload_kg: "50000", wagon_usable_cbm: "65" });
  const [railRes, setRailRes] = useState<{ wagons_by_weight: number; wagons_by_volume: number; estimated_wagons: number } | null>(null);

  const [road, setRoad] = useState({ distance_km: "850", rate_per_km: "2.20", other_charges: "150" });
  const [roadRes, setRoadRes] = useState<{ base_cost: string; other_charges: string; total_road_cost: string } | null>(null);

  useEffect(() => {
    Promise.all([
      api.get<PagedResponse<WagonRow>>("wagons").catch(() => ({ results: [] } as unknown as PagedResponse<WagonRow>)),
      api.get<PagedResponse<VehicleRow>>("vehicles").catch(() => ({ results: [] } as unknown as PagedResponse<VehicleRow>)),
      api.get<PagedResponse<LegRow>>("shipment-legs").catch(() => ({ results: [] } as unknown as PagedResponse<LegRow>)),
    ])
      .then(([w, v, l]) => { setWagons(unwrapList(w)); setVehicles(unwrapList(v)); setLegs(unwrapList(l)); })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  return (
    <AppShell>
      <PageHeader title="Transportation & Logistics" subtitle="Sea, air, railway, road fleet, multimodal legs, and freight calculators" />
      <Alert message={error} onDismiss={() => setError("")} />

      <Tabs
        items={[
          { key: "calculators", label: "Mode Calculators" },
          { key: "legs", label: "Multimodal Legs", count: legs.length },
          { key: "wagons", label: "Railway Wagons", count: wagons.length },
          { key: "fleet", label: "Road Fleet", count: vehicles.length },
        ]}
        active={tab}
        onChange={setTab}
      />

      {tab === "calculators" ? (
        <div className="grid grid-cols-1 gap-6 lg:grid-cols-3">
          <div className="card space-y-3 p-5">
            <h2 className="text-sm font-semibold">Air Chargeable Weight</h2>
            <div className="grid grid-cols-2 gap-2">
              <input className="input text-xs" placeholder="L (cm)" value={air.length_cm} onChange={(e) => setAir({ ...air, length_cm: e.target.value })} />
              <input className="input text-xs" placeholder="W (cm)" value={air.width_cm} onChange={(e) => setAir({ ...air, width_cm: e.target.value })} />
              <input className="input text-xs" placeholder="H (cm)" value={air.height_cm} onChange={(e) => setAir({ ...air, height_cm: e.target.value })} />
              <input className="input text-xs" placeholder="Qty" value={air.quantity} onChange={(e) => setAir({ ...air, quantity: e.target.value })} />
              <input className="input text-xs" placeholder="Gross kg" value={air.gross_weight_kg} onChange={(e) => setAir({ ...air, gross_weight_kg: e.target.value })} />
              <input className="input text-xs" placeholder="Divisor" value={air.divisor} onChange={(e) => setAir({ ...air, divisor: e.target.value })} />
              <input className="input text-xs" placeholder="Rate/kg" value={air.rate_per_kg} onChange={(e) => setAir({ ...air, rate_per_kg: e.target.value })} />
              <input className="input text-xs" placeholder="Surcharges" value={air.surcharges} onChange={(e) => setAir({ ...air, surcharges: e.target.value })} />
            </div>
            <button className="btn-primary w-full text-xs" onClick={async () => setAirRes(await api.post("logistics/air-chargeable-weight", air))}>Calculate Air</button>
            {airRes && <div className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800"><p>Volumetric: <b>{airRes.volumetric_weight_kg} kg</b></p><p>Chargeable: <b>{airRes.chargeable_weight_kg} kg</b></p><p>Est. Freight: <b>{airRes.estimated_freight}</b></p></div>}
          </div>

          <div className="card space-y-3 p-5">
            <h2 className="text-sm font-semibold">Railway Wagon Estimate</h2>
            <div className="grid grid-cols-2 gap-2">
              <input className="input text-xs" placeholder="Cargo kg" value={rail.cargo_weight_kg} onChange={(e) => setRail({ ...rail, cargo_weight_kg: e.target.value })} />
              <input className="input text-xs" placeholder="Cargo CBM" value={rail.cargo_cbm} onChange={(e) => setRail({ ...rail, cargo_cbm: e.target.value })} />
              <input className="input text-xs" placeholder="Wagon payload kg" value={rail.wagon_payload_kg} onChange={(e) => setRail({ ...rail, wagon_payload_kg: e.target.value })} />
              <input className="input text-xs" placeholder="Wagon usable CBM" value={rail.wagon_usable_cbm} onChange={(e) => setRail({ ...rail, wagon_usable_cbm: e.target.value })} />
            </div>
            <button className="btn-primary w-full text-xs" onClick={async () => setRailRes(await api.post("logistics/rail-wagon-estimate", rail))}>Estimate Wagons</button>
            {railRes && <div className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800"><p>By weight: <b>{railRes.wagons_by_weight}</b></p><p>By volume: <b>{railRes.wagons_by_volume}</b></p><p>Estimated wagons: <b>{railRes.estimated_wagons}</b></p></div>}
          </div>

          <div className="card space-y-3 p-5">
            <h2 className="text-sm font-semibold">Road Transport Cost</h2>
            <div className="space-y-2">
              <input className="input text-xs" placeholder="Distance (km)" value={road.distance_km} onChange={(e) => setRoad({ ...road, distance_km: e.target.value })} />
              <input className="input text-xs" placeholder="Rate per km" value={road.rate_per_km} onChange={(e) => setRoad({ ...road, rate_per_km: e.target.value })} />
              <input className="input text-xs" placeholder="Other charges (tolls/fuel/waiting)" value={road.other_charges} onChange={(e) => setRoad({ ...road, other_charges: e.target.value })} />
            </div>
            <button className="btn-primary w-full text-xs" onClick={async () => setRoadRes(await api.post("logistics/road-cost", road))}>Calculate Road</button>
            {roadRes && <div className="rounded-lg bg-slate-50 p-3 text-xs dark:bg-slate-800"><p>Base cost: <b>{roadRes.base_cost}</b></p><p>Other: <b>{roadRes.other_charges}</b></p><p>Total road cost: <b>{roadRes.total_road_cost}</b></p></div>}
          </div>
        </div>
      ) : loading ? <LoadingState /> : tab === "legs" ? (
        legs.length === 0 ? <EmptyState title="No multimodal legs recorded" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Shipment</th><th>Seq</th><th>Mode</th><th>Route</th><th>Provider</th><th className="text-right">Cost</th><th>Status</th></tr></thead>
              <tbody>
                {legs.map((l) => (
                  <tr key={l.id}>
                    <td className="font-mono text-xs font-semibold">{l.shipment_number}</td>
                    <td>{l.sequence}</td>
                    <td className="uppercase text-xs">{l.mode}</td>
                    <td className="text-xs">{l.origin} → {l.destination}</td>
                    <td className="text-xs">{l.provider || "—"}</td>
                    <td className="text-right font-semibold">{l.currency} {l.cost}</td>
                    <td><StatusBadge status={l.status} /></td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : tab === "wagons" ? (
        wagons.length === 0 ? <EmptyState title="No railway wagons configured" /> : (
          <div className="card table-wrap">
            <table className="data-table">
              <thead><tr><th>Code</th><th>Name</th><th>Operator</th><th>Payload (kg)</th><th>Usable CBM</th><th>Available</th></tr></thead>
              <tbody>
                {wagons.map((w) => (
                  <tr key={w.id}><td className="font-mono text-xs">{w.code}</td><td className="font-semibold">{w.name}</td><td>{w.operator || "—"}</td><td>{w.payload_kg}</td><td>{w.usable_cbm}</td><td>{w.is_available ? "Yes" : "No"}</td></tr>
                ))}
              </tbody>
            </table>
          </div>
        )
      ) : vehicles.length === 0 ? <EmptyState title="No road vehicles configured" /> : (
        <div className="card table-wrap">
          <table className="data-table">
            <thead><tr><th>Plate</th><th>Type</th><th>Driver</th><th>Payload (kg)</th><th>Location</th><th>Available</th></tr></thead>
            <tbody>
              {vehicles.map((v) => (
                <tr key={v.id}><td className="font-mono text-xs">{v.registration_no}</td><td className="capitalize text-xs">{v.vehicle_type.replace(/_/g, " ")}</td><td>{v.driver_name || "—"}</td><td>{v.payload_kg}</td><td>{v.current_location || "—"}</td><td>{v.is_available ? "Yes" : "No"}</td></tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </AppShell>
  );
}
