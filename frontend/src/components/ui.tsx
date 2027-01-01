"use client";
import React, { useEffect } from "react";
import { AlertCircle, CheckCircle2, Info, X } from "lucide-react";

const STATUS_MAP: Record<string, { bg: string; dot: string; text: string }> = {
  draft: { bg: "bg-slate-100 dark:bg-slate-800", dot: "bg-slate-400", text: "text-slate-700 dark:text-slate-300" },
  submitted: { bg: "bg-amber-50 dark:bg-amber-950/40", dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-300" },
  pending: { bg: "bg-amber-50 dark:bg-amber-950/40", dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-300" },
  approved: { bg: "bg-blue-50 dark:bg-blue-950/40", dot: "bg-blue-500", text: "text-blue-700 dark:text-blue-300" },
  issued: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  posted: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  open: { bg: "bg-indigo-50 dark:bg-indigo-950/40", dot: "bg-indigo-500", text: "text-indigo-700 dark:text-indigo-300" },
  planned: { bg: "bg-slate-100 dark:bg-slate-800", dot: "bg-slate-400", text: "text-slate-600 dark:text-slate-300" },
  booked: { bg: "bg-indigo-50 dark:bg-indigo-950/40", dot: "bg-indigo-500", text: "text-indigo-700 dark:text-indigo-300" },
  cleared: { bg: "bg-cyan-50 dark:bg-cyan-950/40", dot: "bg-cyan-500", text: "text-cyan-700 dark:text-cyan-300" },
  departed: { bg: "bg-sky-50 dark:bg-sky-950/40", dot: "bg-sky-500", text: "text-sky-700 dark:text-sky-300" },
  arrived: { bg: "bg-violet-50 dark:bg-violet-950/40", dot: "bg-violet-500", text: "text-violet-700 dark:text-violet-300" },
  delivered: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  closed: { bg: "bg-slate-100 dark:bg-slate-800", dot: "bg-slate-500", text: "text-slate-600 dark:text-slate-300" },
  revised: { bg: "bg-purple-50 dark:bg-purple-950/40", dot: "bg-purple-500", text: "text-purple-700 dark:text-purple-300" },
  reversed: { bg: "bg-orange-50 dark:bg-orange-950/40", dot: "bg-orange-500", text: "text-orange-700 dark:text-orange-300" },
  cancelled: { bg: "bg-rose-50 dark:bg-rose-950/40", dot: "bg-rose-500", text: "text-rose-700 dark:text-rose-300" },
  won: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  lost: { bg: "bg-rose-50 dark:bg-rose-950/40", dot: "bg-rose-500", text: "text-rose-700 dark:text-rose-300" },
  go: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  no_go: { bg: "bg-rose-50 dark:bg-rose-950/40", dot: "bg-rose-500", text: "text-rose-700 dark:text-rose-300" },
  buyer: { bg: "bg-blue-50 dark:bg-blue-950/40", dot: "bg-blue-500", text: "text-blue-700 dark:text-blue-300" },
  supplier: { bg: "bg-violet-50 dark:bg-violet-950/40", dot: "bg-violet-500", text: "text-violet-700 dark:text-violet-300" },
  cnf: { bg: "bg-amber-50 dark:bg-amber-950/40", dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-300" },
  seller: { bg: "bg-emerald-50 dark:bg-emerald-950/40", dot: "bg-emerald-500", text: "text-emerald-700 dark:text-emerald-300" },
  shipper: { bg: "bg-sky-50 dark:bg-sky-950/40", dot: "bg-sky-500", text: "text-sky-700 dark:text-sky-300" },
  "90+": { bg: "bg-rose-50 dark:bg-rose-950/40", dot: "bg-rose-500", text: "text-rose-700 dark:text-rose-300" },
  "61-90": { bg: "bg-orange-50 dark:bg-orange-950/40", dot: "bg-orange-500", text: "text-orange-700 dark:text-orange-300" },
  "31-60": { bg: "bg-amber-50 dark:bg-amber-950/40", dot: "bg-amber-500", text: "text-amber-700 dark:text-amber-300" },
};

export function StatusBadge({ status }: { status: string }) {
  const key = String(status || "draft").toLowerCase();
  const s = STATUS_MAP[key] || STATUS_MAP.draft;
  return (
    <span className={`inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium capitalize ${s.bg} ${s.text}`}>
      <span className={`h-1.5 w-1.5 rounded-full ${s.dot}`} />
      {String(status || "draft").replace(/_/g, " ")}
    </span>
  );
}

export function PageHeader({
  title,
  subtitle,
  actions,
  badge,
}: {
  title: string;
  subtitle?: string;
  actions?: React.ReactNode;
  badge?: string;
}) {
  return (
    <div className="mb-6 flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
      <div>
        <div className="flex items-center gap-2.5">
          <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">{title}</h1>
          {badge && (
            <span className="rounded-full bg-brand-50 px-2.5 py-0.5 text-xs font-semibold text-brand-700 dark:bg-brand-950/60 dark:text-brand-300">
              {badge}
            </span>
          )}
        </div>
        {subtitle && <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{subtitle}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2.5">{actions}</div>}
    </div>
  );
}

export function LoadingState({ label = "Loading data..." }: { label?: string }) {
  return (
    <div className="card space-y-3 p-6" aria-label={label}>
      <div className="flex items-center gap-3">
        <div className="h-4 w-36 animate-pulse rounded-md bg-slate-200 dark:bg-slate-800" />
        <div className="ml-auto h-4 w-20 animate-pulse rounded-md bg-slate-200 dark:bg-slate-800" />
      </div>
      {[1, 2, 3, 4].map((n) => (
        <div key={n} className="grid grid-cols-4 gap-4 py-2">
          <div className="h-3.5 animate-pulse rounded bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-3.5 animate-pulse rounded bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-3.5 animate-pulse rounded bg-slate-100 dark:bg-slate-800/70" />
          <div className="h-3.5 animate-pulse rounded bg-slate-100 dark:bg-slate-800/70" />
        </div>
      ))}
    </div>
  );
}

export function EmptyState({
  title,
  description,
  icon,
  action,
}: {
  title: string;
  description?: string;
  icon?: React.ReactNode;
  action?: React.ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-14 text-center">
      <div className="mb-3 flex h-12 w-12 items-center justify-center rounded-2xl bg-slate-100 text-slate-400 dark:bg-slate-800">
        {icon || <Info className="h-5 w-5" />}
      </div>
      <p className="text-sm font-semibold text-slate-900 dark:text-white">{title}</p>
      {description && <p className="mt-1 max-w-sm text-xs text-slate-500">{description}</p>}
      {action && <div className="mt-5">{action}</div>}
    </div>
  );
}

export function Alert({
  kind = "error",
  message,
  onDismiss,
}: {
  kind?: "error" | "success";
  message: string;
  onDismiss?: () => void;
}) {
  if (!message) return null;
  const isErr = kind === "error";
  return (
    <div
      role={isErr ? "alert" : "status"}
      className={`fixed right-5 top-5 z-[100] flex max-w-md items-start justify-between gap-3 rounded-xl border px-4 py-3 text-sm shadow-lg backdrop-blur-sm ${
        isErr
          ? "border-rose-300 bg-rose-50/95 text-rose-800 dark:border-rose-800 dark:bg-rose-950/95 dark:text-rose-200"
          : "border-emerald-300 bg-emerald-50/95 text-emerald-800 dark:border-emerald-800 dark:bg-emerald-950/95 dark:text-emerald-200"
      }`}
    >
      <div className="flex items-start gap-2.5">
        {isErr ? <AlertCircle className="mt-0.5 h-4 w-4 shrink-0" /> : <CheckCircle2 className="mt-0.5 h-4 w-4 shrink-0" />}
        <span className="font-medium leading-snug">{message}</span>
      </div>
      {onDismiss && (
        <button onClick={onDismiss} aria-label="Dismiss notification" className="rounded-lg p-1 opacity-70 hover:bg-black/5 hover:opacity-100">
          <X className="h-3.5 w-3.5" />
        </button>
      )}
    </div>
  );
}

export function Modal({
  open,
  title,
  subtitle,
  onClose,
  children,
  wide = false,
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
  wide?: boolean;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-slate-950/50 p-4 backdrop-blur-sm">
      <div className={`card max-h-[90vh] w-full overflow-y-auto shadow-pop ${wide ? "max-w-3xl" : "max-w-lg"}`}>
        <div className="sticky top-0 z-10 flex items-start justify-between border-b border-slate-200/80 bg-white/95 px-6 py-4 backdrop-blur dark:border-slate-800 dark:bg-slate-900/95">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 hover:text-slate-700 dark:hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="p-6">{children}</div>
      </div>
    </div>
  );
}

export function SlideOver({
  open,
  title,
  subtitle,
  onClose,
  children,
}: {
  open: boolean;
  title: string;
  subtitle?: string;
  onClose: () => void;
  children: React.ReactNode;
}) {
  useEffect(() => {
    if (!open) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [open, onClose]);

  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex justify-end bg-slate-950/40 backdrop-blur-[2px]">
      <div className="flex-1" onClick={onClose} />
      <div className="flex h-full w-full max-w-xl flex-col border-l border-slate-200 bg-white shadow-pop dark:border-slate-800 dark:bg-slate-900">
        <div className="flex items-start justify-between border-b border-slate-200 px-6 py-4 dark:border-slate-800">
          <div>
            <h2 className="text-base font-semibold text-slate-900 dark:text-white">{title}</h2>
            {subtitle && <p className="mt-0.5 text-xs text-slate-500">{subtitle}</p>}
          </div>
          <button onClick={onClose} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-100 dark:hover:bg-slate-800">
            <X className="h-4 w-4" />
          </button>
        </div>
        <div className="flex-1 overflow-y-auto p-6">{children}</div>
      </div>
    </div>
  );
}

export function Tabs<T extends string>({
  items,
  active,
  onChange,
}: {
  items: { key: T; label: string; count?: number }[];
  active: T;
  onChange: (key: T) => void;
}) {
  return (
    <div className="mb-5 inline-flex flex-wrap gap-1 rounded-xl border border-slate-200/80 bg-white p-1 shadow-soft dark:border-slate-800 dark:bg-slate-900">
      {items.map((item) => {
        const isActive = item.key === active;
        return (
          <button
            key={item.key}
            onClick={() => onChange(item.key)}
            className={`inline-flex items-center gap-1.5 rounded-lg px-3.5 py-1.5 text-sm font-medium transition-all ${
              isActive
                ? "bg-brand-600 text-white shadow-sm"
                : "text-slate-600 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
            }`}
          >
            <span>{item.label}</span>
            {item.count !== undefined && (
              <span
                className={`rounded-full px-1.5 py-0.5 text-[10px] font-semibold ${
                  isActive ? "bg-white/20 text-white" : "bg-slate-100 text-slate-500 dark:bg-slate-800"
                }`}
              >
                {item.count}
              </span>
            )}
          </button>
        );
      })}
    </div>
  );
}

export function ProgressStepper({
  steps,
  current,
}: {
  steps: string[];
  current: string;
}) {
  const idx = Math.max(steps.indexOf(current), 0);
  return (
    <div className="flex items-center gap-1 overflow-x-auto pb-1">
      {steps.map((step, i) => {
        const done = i < idx;
        const active = i === idx;
        return (
          <React.Fragment key={step}>
            <div className="flex shrink-0 items-center gap-2">
              <div
                className={`flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-semibold transition-all ${
                  active
                    ? "bg-brand-600 text-white ring-4 ring-brand-500/20"
                    : done
                    ? "bg-emerald-500 text-white"
                    : "bg-slate-200 text-slate-500 dark:bg-slate-800 dark:text-slate-400"
                }`}
              >
                {done ? "✓" : i + 1}
              </div>
              <span
                className={`text-xs font-medium capitalize ${
                  active ? "text-slate-900 dark:text-white" : done ? "text-emerald-700 dark:text-emerald-400" : "text-slate-400"
                }`}
              >
                {step}
              </span>
            </div>
            {i < steps.length - 1 && (
              <div className={`h-0.5 min-w-[24px] flex-1 rounded ${i < idx ? "bg-emerald-400" : "bg-slate-200 dark:bg-slate-800"}`} />
            )}
          </React.Fragment>
        );
      })}
    </div>
  );
}
