"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { CheckCircle2, Eye, EyeOff, Globe2, Lock, ShieldCheck, Ship } from "lucide-react";
import { api, ApiError, setCsrfToken } from "@/lib/api";
import { useAuth } from "@/lib/auth";
import { Alert } from "@/components/ui";

export default function LoginPage() {
  const router = useRouter();
  const { refresh } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPw, setShowPw] = useState(false);
  const [totpCode, setTotpCode] = useState("");
  const [need2fa, setNeed2fa] = useState(false);
  const [resetMode, setResetMode] = useState(false);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [submitting, setSubmitting] = useState(false);

  const handleLogin = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);
    try {
      const res = await api.post<{ csrfToken?: string }>("auth/login", {
        email,
        password,
        totp_code: totpCode,
      });
      if (res.csrfToken) setCsrfToken(res.csrfToken);
      await refresh();
      router.replace("/dashboard");
    } catch (err) {
      const apiErr = err as ApiError;
      if (apiErr.code === "two_factor_required") setNeed2fa(true);
      setError(apiErr.message || "Sign in failed.");
    } finally {
      setSubmitting(false);
    }
  };

  const handleReset = async (e: React.FormEvent) => {
    e.preventDefault();
    setError("");
    setSuccess("");
    setSubmitting(true);
    try {
      const res = await api.post<{ detail: string }>("auth/password-reset", { email });
      setSuccess(res.detail);
    } catch (err) {
      setError((err as ApiError).message || "Could not send reset request.");
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="grid min-h-screen lg:grid-cols-12">
      {/* Left Brand Showcase */}
      <div className="relative hidden flex-col justify-between overflow-hidden bg-gradient-to-br from-slate-950 via-indigo-950 to-brand-900 p-12 text-white lg:col-span-6 lg:flex">
        <div className="pointer-events-none absolute -right-24 -top-24 h-96 w-96 rounded-full bg-brand-500/20 blur-3xl" />
        <div className="pointer-events-none absolute -bottom-32 -left-20 h-96 w-96 rounded-full bg-sky-500/15 blur-3xl" />

        <div className="relative flex items-center gap-3">
          <div className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white/10 ring-1 ring-white/20 backdrop-blur">
            <Ship className="h-6 w-6 text-indigo-200" />
          </div>
          <div>
            <p className="text-lg font-bold tracking-tight">T Docs 2.0</p>
            <p className="text-xs text-indigo-200/80">Enterprise Import–Export ERP</p>
          </div>
        </div>

        <div className="relative my-auto max-w-lg space-y-6">
          <h2 className="text-4xl font-bold leading-tight tracking-tight">
            One shipment. Entered once. Zero retyping.
          </h2>
          <p className="text-base leading-relaxed text-indigo-100/80">
            Manage quotations, proformas, sales orders, customs, landed cost, LCs, and balanced double-entry accounting in a single company-isolated workspace.
          </p>
          <div className="grid gap-3 pt-2">
            {[
              { icon: ShieldCheck, text: "Strict company isolation, Argon2 auth, optional 2FA & immutable audit trail" },
              { icon: Globe2, text: "Dated country & tax rule packs (Ethiopia FXD/04/2026, BD FY27, EU EUDR/CBAM)" },
              { icon: CheckCircle2, text: "Server-verified Decimal math for totals, weights, CBM, and FX gain/loss" },
            ].map(({ icon: Icon, text }) => (
              <div key={text} className="flex items-start gap-3 rounded-xl bg-white/5 p-3.5 ring-1 ring-white/10 backdrop-blur-sm">
                <Icon className="mt-0.5 h-5 w-5 shrink-0 text-indigo-300" />
                <span className="text-sm text-indigo-50/90">{text}</span>
              </div>
            ))}
          </div>
        </div>

        <p className="relative text-xs text-indigo-200/60">
          T Docs 2.0 · Django REST API + Next.js App Router
        </p>
      </div>

      {/* Right Auth Form */}
      <div className="flex flex-col items-center justify-center bg-[#f6f8fc] p-6 sm:p-10 lg:col-span-6 dark:bg-[#090d16]">
        <div className="mb-6 flex items-center gap-2.5 lg:hidden">
          <div className="flex h-10 w-10 items-center justify-center rounded-xl bg-brand-600 text-white">
            <Ship className="h-5 w-5" />
          </div>
          <span className="text-lg font-bold text-slate-900 dark:text-white">T Docs 2.0</span>
        </div>

        <div className="card w-full max-w-md p-8 shadow-card">
          <div className="mb-6">
            <h1 className="text-2xl font-bold tracking-tight text-slate-900 dark:text-white">
              {resetMode ? "Reset password" : "Welcome back"}
            </h1>
            <p className="mt-1 text-sm text-slate-500">
              {resetMode ? "Enter your email to receive a one-time reset link." : "Sign in to your trade operations workspace."}
            </p>
          </div>

          <Alert kind="error" message={error} onDismiss={() => setError("")} />
          <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

          {!resetMode ? (
            <form onSubmit={handleLogin} className="space-y-4">
              <div>
                <label className="label">Work Email</label>
                <input
                  className="input"
                  type="email"
                  required
                  autoComplete="email"
                  value={email}
                  onChange={(e) => setEmail(e.target.value)}
                  placeholder="name@company.com"
                />
              </div>
              <div>
                <label className="label">Password</label>
                <div className="relative">
                  <input
                    className="input pr-10"
                    type={showPw ? "text" : "password"}
                    required
                    autoComplete="current-password"
                    value={password}
                    onChange={(e) => setPassword(e.target.value)}
                    placeholder="Enter your password"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPw((v) => !v)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-slate-600"
                    aria-label="Toggle password visibility"
                  >
                    {showPw ? <EyeOff className="h-4 w-4" /> : <Eye className="h-4 w-4" />}
                  </button>
                </div>
              </div>
              {need2fa && (
                <div>
                  <label className="label">Authenticator / Recovery Code</label>
                  <input
                    className="input font-mono tracking-widest"
                    type="text"
                    required
                    value={totpCode}
                    onChange={(e) => setTotpCode(e.target.value)}
                    placeholder="000000"
                  />
                </div>
              )}
              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                <Lock className="h-4 w-4" />
                {submitting ? "Signing in..." : "Sign in to workspace"}
              </button>

              <div className="flex items-center justify-between pt-1 text-xs">
                <button type="button" onClick={() => setResetMode(true)} className="font-medium text-brand-600 hover:underline">
                  Forgot password?
                </button>
                <span className="text-slate-400">Session protected</span>
              </div>

              <div className="mt-4 rounded-xl border border-dashed border-slate-200 bg-slate-50/70 p-3 dark:border-slate-700 dark:bg-slate-800/40">
                <p className="mb-2 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Quick fill (local dev demo)</p>
                <div className="flex flex-wrap gap-2">
                  <button
                    type="button"
                    onClick={() => { setEmail("admin@tdocs.local"); setPassword("ChangeMe!2027"); }}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-brand-400 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  >
                    Admin Demo
                  </button>
                  <button
                    type="button"
                    onClick={() => { setEmail("accounts@tdocs.local"); setPassword("ChangeMe!2027"); }}
                    className="rounded-lg border border-slate-200 bg-white px-2.5 py-1 text-xs font-medium text-slate-700 hover:border-brand-400 hover:text-brand-700 dark:border-slate-700 dark:bg-slate-900 dark:text-slate-200"
                  >
                    Accounts Demo
                  </button>
                </div>
              </div>
            </form>
          ) : (
            <form onSubmit={handleReset} className="space-y-4">
              <div>
                <label className="label">Account Email</label>
                <input className="input" type="email" required value={email} onChange={(e) => setEmail(e.target.value)} placeholder="name@company.com" />
              </div>
              <button type="submit" disabled={submitting} className="btn-primary w-full py-3">
                {submitting ? "Sending..." : "Send reset link"}
              </button>
              <button type="button" onClick={() => setResetMode(false)} className="w-full text-center text-xs font-medium text-slate-500 hover:text-slate-800 hover:underline">
                Back to sign in
              </button>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
