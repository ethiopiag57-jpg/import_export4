"use client";
import React, { useEffect, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  ArrowLeftRight,
  BarChart3,
  Boxes,
  Building2,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  CreditCard,
  FileCheck2,
  LifeBuoy,
  LogOut,
  Menu,
  Moon,
  Settings,
  ShieldAlert,
  ShieldCheck,
  Sun,
  UserCircle,
  X,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { LoadingState } from "./ui";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
}

const PLATFORM_GROUPS: { id: string; label: string; items: NavItem[] }[] = [
  {
    id: "main",
    label: "Main",
    items: [{ href: "/platform-admin", label: "Dashboard", icon: ShieldCheck }],
  },
  {
    id: "companies",
    label: "Company Management",
    items: [
      { href: "/platform-admin/companies", label: "Companies", icon: Building2 },
      { href: "/platform-admin/registrations", label: "Registrations", icon: ClipboardCheck },
    ],
  },
  {
    id: "subscriptions",
    label: "Subscription Management",
    items: [{ href: "/platform-admin/subscriptions", label: "Plans & Subscriptions", icon: CreditCard }],
  },
  {
    id: "config",
    label: "Platform Configuration",
    items: [
      { href: "/platform-admin/modules", label: "Module Management", icon: Boxes },
      { href: "/platform-admin/settings", label: "Platform Settings", icon: Settings },
    ],
  },
  {
    id: "security",
    label: "Security & Monitoring",
    items: [
      { href: "/platform-admin/security", label: "Security Center", icon: ShieldAlert },
      { href: "/platform-admin/audit-logs", label: "Audit Logs", icon: FileCheck2 },
      { href: "/platform-admin/system-health", label: "System Health", icon: Activity },
    ],
  },
  {
    id: "support",
    label: "Support",
    items: [{ href: "/platform-admin/support", label: "Support Tickets", icon: LifeBuoy }],
  },
  {
    id: "reports",
    label: "Reports",
    items: [{ href: "/platform-admin/reports", label: "Platform Reports", icon: BarChart3 }],
  },
];

export function PlatformAdminShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [dark, setDark] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
    if (!loading && user && !user.is_superuser && !user.is_staff) router.replace("/dashboard");
  }, [loading, user, router]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("tdocs-theme") : null;
    if (saved === "dark") {
      setDark(true);
      document.documentElement.classList.add("dark");
    }
    let initial: Record<string, boolean> = {};
    try {
      const raw = typeof window !== "undefined" ? localStorage.getItem("tdocs-platform-groups") : null;
      if (raw) initial = JSON.parse(raw);
    } catch {
      initial = {};
    }
    const activeGroup = PLATFORM_GROUPS.find((g) =>
      g.items.some((n) => pathname === n.href || (n.href !== "/platform-admin" && pathname.startsWith(n.href + "/")))
    );
    if (activeGroup && initial[activeGroup.id] === undefined) {
      initial[activeGroup.id] = true;
    }
    setOpenGroups(initial);
  }, [pathname]);

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => {
      const next = { ...prev, [id]: !prev[id] };
      try {
        localStorage.setItem("tdocs-platform-groups", JSON.stringify(next));
      } catch {
        // ignore
      }
      return next;
    });
  };

  const toggleDark = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("tdocs-theme", next ? "dark" : "light");
  };

  if (loading || !user) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f6f8fc] p-6 dark:bg-[#090d16]">
        <div className="w-full max-w-md"><LoadingState label="Loading Platform Administration..." /></div>
      </div>
    );
  }

  const sidebarBody = (isMobile = false) => (
    <div className="flex h-full flex-col bg-slate-950 text-slate-300">
      <div className="flex h-16 items-center justify-between border-b border-slate-800 px-4">
        <Link href="/platform-admin" className="flex items-center gap-2.5">
          <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-gradient-to-br from-indigo-500 to-violet-600 text-white">
            <ShieldCheck className="h-5 w-5" />
          </div>
          <div className="leading-tight">
            <p className="text-sm font-bold text-white">T DOCS 2.0</p>
            <p className="text-[10px] font-semibold uppercase tracking-widest text-indigo-300/80">Super Admin</p>
          </div>
        </Link>
        {isMobile && (
          <button onClick={() => setDrawerOpen(false)} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800">
            <X className="h-5 w-5" />
          </button>
        )}
      </div>

      <nav className="flex-1 space-y-2.5 overflow-y-auto px-3 py-4">
        {PLATFORM_GROUPS.map((group) => {
          const isOpen = Boolean(openGroups[group.id]);
          return (
            <div key={group.id}>
              <button
                type="button"
                onClick={() => toggleGroup(group.id)}
                className="mb-1 flex w-full items-center justify-between px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-300"
              >
                <span>{group.label}</span>
                {isOpen ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
              </button>
              {isOpen && (
                <div className="space-y-0.5">
                  {group.items.map(({ href, label, icon: Icon }) => {
                    const active = pathname === href || (href !== "/platform-admin" && pathname.startsWith(href + "/"));
                    return (
                      <Link
                        key={href}
                        href={href}
                        onClick={() => setDrawerOpen(false)}
                        className={`flex items-center gap-3 rounded-xl px-3 py-2 text-[13px] font-medium transition ${
                          active
                            ? "bg-indigo-600/25 text-white ring-1 ring-indigo-500/40"
                            : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
                        }`}
                      >
                        <Icon className={`h-4 w-4 shrink-0 ${active ? "text-indigo-400" : "text-slate-500"}`} />
                        <span className="truncate">{label}</span>
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          );
        })}
      </nav>

      <div className="space-y-1 border-t border-slate-800 p-3 text-xs">
        <Link href="/platform-admin/profile" className="flex items-center gap-2 rounded-lg px-3 py-2 text-slate-300 hover:bg-slate-900">
          <UserCircle className="h-3.5 w-3.5 text-indigo-400" /> My Profile
        </Link>
        <button
          onClick={async () => { await logout(); router.replace("/login"); }}
          className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-rose-400 hover:bg-rose-950/40"
        >
          <LogOut className="h-3.5 w-3.5" /> Sign out ({user.email})
        </button>
      </div>
    </div>
  );

  return (
    <div className="flex min-h-screen">
      <aside className="hidden w-[256px] shrink-0 md:block">
        <div className="sticky top-0 h-screen">{sidebarBody(false)}</div>
      </aside>

      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-slate-950/60" onClick={() => setDrawerOpen(false)} />
          <aside className="relative z-10 w-72 max-w-[85vw]">{sidebarBody(true)}</aside>
        </div>
      )}

      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur-md sm:px-6 dark:border-slate-800/80 dark:bg-slate-900/85">
          <div className="flex items-center gap-3">
            <button onClick={() => setDrawerOpen(true)} className="rounded-xl p-2 text-slate-600 hover:bg-slate-100 md:hidden dark:text-slate-300">
              <Menu className="h-5 w-5" />
            </button>
            <span className="rounded-full bg-indigo-50 px-2.5 py-0.5 text-[11px] font-semibold text-indigo-700 dark:bg-indigo-950 dark:text-indigo-300">
              Platform Administration
            </span>
          </div>
          <button onClick={toggleDark} className="rounded-xl p-2 text-slate-500 hover:bg-slate-100 dark:text-slate-400 dark:hover:bg-slate-800">
            {dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
          </button>
        </header>
        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>
    </div>
  );
}
