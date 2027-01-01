"use client";
import React, { useEffect, useState } from "react";
import { PlatformAdminShell } from "@/components/PlatformAdminShell";
import { Alert, LoadingState, PageHeader } from "@/components/ui";
import { api, ApiError } from "@/lib/api";

interface PlatformSettingsData {
  id: string;
  platform_name: string;
  default_language: string;
  default_timezone: string;
  maintenance_mode: boolean;
  maintenance_message: string;
  password_min_length: number;
  login_max_attempts: number;
  session_timeout_seconds: number;
  smtp_host: string;
  sms_provider: string;
  storage_backend: string;
  version: number;
}

export default function PlatformSettingsPage() {
  const [form, setForm] = useState<PlatformSettingsData | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [success, setSuccess] = useState("");

  useEffect(() => {
    api
      .get<PlatformSettingsData>("platform/settings")
      .then(setForm)
      .catch((e: ApiError) => setError(e.message))
      .finally(() => setLoading(false));
  }, []);

  const save = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!form) return;
    setError("");
    try {
      const updated = await api.patch<PlatformSettingsData>("platform/settings", form);
      setForm(updated);
      setSuccess("Platform settings saved.");
    } catch (err) {
      setError((err as ApiError).message);
    }
  };

  return (
    <PlatformAdminShell>
      <PageHeader title="Platform Settings" subtitle="Global SaaS branding, security policies, email/SMS, storage, and maintenance mode" />
      <Alert message={error} onDismiss={() => setError("")} />
      <Alert kind="success" message={success} onDismiss={() => setSuccess("")} />

      {loading ? <LoadingState /> : form ? (
        <form onSubmit={save} className="card max-w-3xl space-y-5 p-6">
          <div className="grid grid-cols-1 gap-4 sm:grid-cols-2">
            <div><label className="label">Platform Name</label><input className="input" value={form.platform_name} onChange={(e) => setForm({ ...form, platform_name: e.target.value })} /></div>
            <div><label className="label">Default Language</label><input className="input" value={form.default_language} onChange={(e) => setForm({ ...form, default_language: e.target.value })} /></div>
            <div><label className="label">Default Timezone</label><input className="input" value={form.default_timezone} onChange={(e) => setForm({ ...form, default_timezone: e.target.value })} /></div>
            <div><label className="label">Storage Backend</label><input className="input" value={form.storage_backend} onChange={(e) => setForm({ ...form, storage_backend: e.target.value })} /></div>
            <div><label className="label">Min Password Length</label><input className="input" type="number" value={form.password_min_length} onChange={(e) => setForm({ ...form, password_min_length: Number(e.target.value) })} /></div>
            <div><label className="label">Login Max Attempts</label><input className="input" type="number" value={form.login_max_attempts} onChange={(e) => setForm({ ...form, login_max_attempts: Number(e.target.value) })} /></div>
            <div><label className="label">Session Timeout (sec)</label><input className="input" type="number" value={form.session_timeout_seconds} onChange={(e) => setForm({ ...form, session_timeout_seconds: Number(e.target.value) })} /></div>
            <div><label className="label">SMTP Host</label><input className="input" value={form.smtp_host} onChange={(e) => setForm({ ...form, smtp_host: e.target.value })} /></div>
            <div><label className="label">SMS Provider</label><input className="input" value={form.sms_provider} onChange={(e) => setForm({ ...form, sms_provider: e.target.value })} /></div>
          </div>
          <label className="flex items-center gap-2 text-sm font-medium">
            <input type="checkbox" checked={form.maintenance_mode} onChange={(e) => setForm({ ...form, maintenance_mode: e.target.checked })} />
            Enable Platform Maintenance Mode
          </label>
          {form.maintenance_mode && (
            <div><label className="label">Maintenance Message</label><input className="input" value={form.maintenance_message} onChange={(e) => setForm({ ...form, maintenance_message: e.target.value })} /></div>
          )}
          <div className="flex justify-end"><button type="submit" className="btn-primary">Save Settings</button></div>
        </form>
      ) : null}
    </PlatformAdminShell>
  );
}
