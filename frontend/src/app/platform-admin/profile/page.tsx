"use client";
import React, { useState } from "react";
import { useRouter } from "next/navigation";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, PageHeader, StatusBadge } from "@/components/ui";
import { api, ApiError } from "@/lib/api";
import { useAuth } from "@/lib/auth";

export default function PlatformAdminProfilePage() {
  const { user, logout, refresh } = useAuth();
  const router = useRouter();
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");
  const [resetting, setResetting] = useState(false);

  const triggerPasswordReset = async () => {
    if (!user?.email) return;
    setError("");
    setResetting(true);
    try {
      const res = await api.post<{ detail: string }>("auth/password-reset", { email: user.email });
      setSuccess(res.detail || "Password reset instructions generated.");
      await refresh();
    } catch (e) {
      setError((e as ApiError).message);
    } finally {
      setResetting(false);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader
        title="My Profile"
        subtitle="Platform Super Admin account details, security status, and session control"
      />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <div className="card space-y-4 p-6">
          <h2 className="text-sm font-semibold">Account Information</h2>
          <dl className="space-y-3 text-sm">
            <div className="flex justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
              <dt className="text-slate-500">Full Name</dt>
              <dd className="font-semibold">{user?.name || "Platform Super Admin"}</dd>
            </div>
            <div className="flex justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
              <dt className="text-slate-500">Email</dt>
              <dd className="font-mono text-xs">{user?.email}</dd>
            </div>
            <div className="flex justify-between border-b border-slate-100 pb-2 dark:border-slate-800">
              <dt className="text-slate-500">Platform Role</dt>
              <dd><StatusBadge status={user?.is_superuser ? "active" : "pending"} /></dd>
            </div>
            <div className="flex justify-between">
              <dt className="text-slate-500">Two-Factor Authentication</dt>
              <dd><StatusBadge status={user?.two_factor_enabled ? "active" : "inactive"} /></dd>
            </div>
          </dl>
        </div>

        <div className="card space-y-4 p-6">
          <h2 className="text-sm font-semibold">Security &amp; Session</h2>
          <p className="text-xs text-slate-500">
            Request a one-time password reset token or sign out of the Platform Administration console.
          </p>
          <div className="flex flex-wrap gap-3 pt-2">
            <button type="button" className="btn-secondary" disabled={resetting} onClick={triggerPasswordReset}>
              {resetting ? "Sending..." : "Change / Reset Password"}
            </button>
            <button
              type="button"
              className="btn-primary bg-rose-600 hover:bg-rose-700"
              onClick={async () => { await logout(); router.replace("/login"); }}
            >
              Sign Out
            </button>
          </div>
        </div>
      </div>
    </PlatformAdminShell>
  );
}
