"use client";
import React, { useEffect, useState } from "react";
import { BookOpen, Plus, Send, Trash2 } from "lucide-react";
import { AppShell } from "@/components/AppShell";
import { Alert, EmptyState, LoadingState, Modal, PageHeader } from "@/components/ui";
import { api, ApiError, fmtMoney, PagedResponse, unwrapList } from "@/lib/api";

interface Catalogue {
  id: string;
  title: string;
  partner_name: string | null;
  currency: string;
  items: { id: string; sku_snapshot: string; name_snapshot: string; moq: string; price: string; currency: string }[];
  send_logs: { id: string; recipients: string[]; status: string; created_at: string }[];
}
interface RefItem { id: string; name: string; sku?: string; selling_price?: string; }

export default function CataloguesPage() {
  const [items, setItems] = useState<Catalogue[]>([]);
  const [buyers, setBuyers] = useState<RefItem[]>([]);
  const [products, setProducts] = useState<RefItem[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [open, setOpen] = useState(false);

  const [title, setTitle] = useState("");
  const [partner, setPartner] = useState("");
  const [currency, setCurrency] = useState("USD");
  const [catItems, setCatItems] = useState([{ product: "", moq: "100", price: "0" }]);

  const load = () => {
    setLoading(true);
    Promise.all([
      api.get<PagedResponse<Catalogue>>("catalogues"),
      api.get<PagedResponse<RefItem>>("partners?partner_type=buyer"),
      api.get<PagedResponse<RefItem>>("products"),
    ])
      .then(([c, b, p]) => {
        setItems(unwrapList(c));
        setBuyers(unwrapList(b));
        setProducts(unwrapList(p));
      })
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  };

  useEffect(() => {
    load();
  }, []);

  const sendCatalogue = async (cat: Catalogue) => {
    const raw = window.prompt("Enter recipient email(s), comma-separated:");
    if (!raw) return;
    try {
      await api.post(`catalogues/${cat.id}/send`, { recipients: raw });
      setSuccess(`Catalogue '${cat.title}' sent.`);
      load();
    } catch (e) {
      setError((e as ApiError).message);
    }
  };

  const create = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    try {
      await api.post("catalogues", {
        title,
        partner: partner || null,
        currency,
        items: catItems.filter((i) => i.product).map((i) => ({ ...i, currency })),
      });
      setOpen(false);
      setTitle("");
      setCatItems([{ product: "", moq: "100", price: "0" }]);
      setSuccess("Catalogue created.");
      load();
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <AppShell>
      <PageHeader
        title="Catalogues"
        subtitle="Curated product lists with MOQ snapshots and recipient send history"
        actions={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> New Catalogue</button>}
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />
      {loading ? (
        <LoadingState />
      ) : items.length === 0 ? (
        <EmptyState
          title="No catalogues created yet"
          description="Pick products, set MOQ and pricing, and send to buyers."
          icon={<BookOpen className="h-5 w-5" />}
          action={<button className="btn-primary" onClick={() => setOpen(true)}><Plus className="h-4 w-4" /> Create Catalogue</button>}
        />
      ) : (
        <div className="grid gap-5 md:grid-cols-2">
          {items.map((c) => (
            <div key={c.id} className="card card-hover p-6">
              <div className="flex items-start justify-between">
                <div>
                  <h3 className="text-base font-semibold text-slate-900 dark:text-white">{c.title}</h3>
                  <p className="text-xs text-slate-500">{c.partner_name || "General Catalogue"} · {c.currency} · {c.items.length} items</p>
                </div>
                <button className="btn-secondary py-1.5 text-xs" onClick={() => sendCatalogue(c)}>
                  <Send className="h-3.5 w-3.5" /> Send Email
                </button>
              </div>
              <div className="mt-4 divide-y divide-slate-100 text-xs dark:divide-slate-800">
                {c.items.map((it) => (
                  <div key={it.id} className="flex items-center justify-between py-2">
                    <span>
                      <span className="font-mono font-semibold text-slate-700 dark:text-slate-200">{it.sku_snapshot}</span> · {it.name_snapshot}
                      <span className="ml-2 text-slate-400">MOQ {it.moq}</span>
                    </span>
                    <span className="font-semibold tabular-nums">{fmtMoney(it.price, it.currency)}</span>
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}

      <Modal open={open} title="New Catalogue" onClose={() => setOpen(false)} wide>
        <form onSubmit={create} className="space-y-4">
          <div className="grid grid-cols-1 gap-3 sm:grid-cols-3">
            <div className="sm:col-span-2"><label className="label">Catalogue Title</label><input className="input" required value={title} onChange={(e) => setTitle(e.target.value)} placeholder="Q1 2027 Specialty Coffee Offer" /></div>
            <div><label className="label">Currency</label><input className="input" maxLength={3} value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} /></div>
          </div>
          <div>
            <label className="label">Buyer (optional)</label>
            <select className="input" value={partner} onChange={(e) => setPartner(e.target.value)}>
              <option value="">General (all buyers)</option>
              {buyers.map((b) => <option key={b.id} value={b.id}>{b.name}</option>)}
            </select>
          </div>
          <div className="space-y-2">
            <div className="flex items-center justify-between">
              <label className="label mb-0">Products</label>
              <button type="button" className="btn-secondary py-1 text-xs" onClick={() => setCatItems([...catItems, { product: "", moq: "100", price: "0" }])}>+ Add item</button>
            </div>
            {catItems.map((it, idx) => (
              <div key={idx} className="grid grid-cols-12 items-center gap-2 rounded-xl border border-slate-200/80 bg-slate-50/50 p-2 dark:border-slate-800 dark:bg-slate-800/30">
                <select
                  className="input col-span-6"
                  required
                  value={it.product}
                  onChange={(e) => {
                    const p = products.find((x) => x.id === e.target.value);
                    const n = [...catItems];
                    n[idx] = { ...it, product: e.target.value, price: p?.selling_price || it.price };
                    setCatItems(n);
                  }}
                >
                  <option value="">Select product...</option>
                  {products.map((p) => <option key={p.id} value={p.id}>{p.sku} — {p.name}</option>)}
                </select>
                <input className="input col-span-2" type="number" step="1" placeholder="MOQ" value={it.moq} onChange={(e) => { const n = [...catItems]; n[idx] = { ...it, moq: e.target.value }; setCatItems(n); }} />
                <input className="input col-span-3" type="number" step="0.01" placeholder="Price" value={it.price} onChange={(e) => { const n = [...catItems]; n[idx] = { ...it, price: e.target.value }; setCatItems(n); }} />
                <button type="button" className="col-span-1 flex justify-center text-slate-400 hover:text-rose-600" onClick={() => setCatItems(catItems.filter((_, i) => i !== idx))}><Trash2 className="h-4 w-4" /></button>
              </div>
            ))}
          </div>
          <div className="flex justify-end gap-2 pt-2"><button type="button" className="btn-secondary" onClick={() => setOpen(false)}>Cancel</button><button type="submit" className="btn-primary">Create Catalogue</button></div>
        </form>
      </Modal>
    </AppShell>
  );
}
