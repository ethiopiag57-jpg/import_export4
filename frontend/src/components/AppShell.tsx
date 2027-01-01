"use client";
import React, { useEffect, useMemo, useState } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Activity,
  BarChart3,
  Bell,
  BookOpen,
  Boxes,
  Building2,
  Calculator,
  ChevronDown,
  ChevronRight,
  ClipboardCheck,
  Command,
  CreditCard,
  FileCheck2,
  FileText,
  Gavel,
  GitBranch,
  Layers,
  LayoutDashboard,
  LogOut,
  Menu,
  Moon,
  Package,
  PanelLeftClose,
  PanelLeftOpen,
  Plus,
  ReceiptText,
  Search,
  Settings,
  ShieldCheck,
  Ship,
  ShoppingCart,
  Sun,
  Users,
  Wallet,
  X,
  Zap,
} from "lucide-react";
import { useAuth } from "@/lib/auth";
import { api, PagedResponse, unwrapList } from "@/lib/api";
import { LoadingState } from "./ui";

interface NavItem {
  href: string;
  label: string;
  icon: React.ComponentType<{ className?: string }>;
  module?: string;
}

const NAV_GROUPS: { id: string; label: string; items: NavItem[] }[] = [
  {
    id: "overview",
    label: "Overview",
    items: [{ href: "/dashboard", label: "Dashboard", icon: LayoutDashboard }],
  },
  {
    id: "company",
    label: "Company Workspace",
    items: [
      { href: "/company/dashboard", label: "Company Overview", icon: Building2 },
      { href: "/company/profile", label: "Company Profile", icon: FileText },
      { href: "/company/branches", label: "Branches", icon: GitBranch },
      { href: "/company/departments", label: "Departments", icon: Layers },
      { href: "/company/employees", label: "Employees", icon: Users },
      { href: "/company/roles", label: "Roles & Permissions", icon: ShieldCheck },
      { href: "/company/settings", label: "Company Settings", icon: Settings },
    ],
  },
  {
    id: "setup",
    label: "Trade Setup",
    items: [
      { href: "/partners", label: "Partners & Banks", icon: Users },
      { href: "/products", label: "Products & HS", icon: Package },
      { href: "/catalogues", label: "Catalogues", icon: BookOpen },
    ],
  },
  {
    id: "sales",
    label: "Sales Flow",
    items: [
      { href: "/exports", label: "Exports Dashboard", icon: Ship, module: "export" },
      { href: "/sales/quotations", label: "Quotations", icon: FileText, module: "sales" },
      { href: "/sales/proformas", label: "Proformas", icon: ReceiptText, module: "sales" },
      { href: "/sales/orders", label: "Sales Orders", icon: FileCheck2, module: "sales" },
    ],
  },
  {
    id: "ops",
    label: "Operations",
    items: [
      { href: "/imports", label: "Imports", icon: Package, module: "import" },
      { href: "/purchasing", label: "Purchasing", icon: ShoppingCart, module: "procurement" },
      { href: "/inventory", label: "Inventory & Tax", icon: Boxes, module: "warehouse" },
      { href: "/cargo", label: "Cargo Calculator", icon: Calculator, module: "cargo" },
      { href: "/shipments", label: "Shipments", icon: Ship, module: "logistics" },
      { href: "/logistics", label: "Transport & Fleet", icon: Layers, module: "logistics" },
      { href: "/freight", label: "Freight & Costs", icon: Wallet, module: "logistics" },
      { href: "/tenders", label: "Tenders", icon: Gavel, module: "procurement" },
    ],
  },
  {
    id: "finance",
    label: "Finance & BI",
    items: [
      { href: "/finance", label: "Finance & LC", icon: Wallet, module: "finance" },
      { href: "/accounting", label: "Accounting", icon: Calculator, module: "accounting" },
      { href: "/reports", label: "Reports", icon: BarChart3, module: "reporting" },
    ],
  },
  {
    id: "admin",
    label: "Governance",
    items: [
      { href: "/automation", label: "Automation & Tasks", icon: Zap, module: "integrations" },
      { href: "/settings", label: "Settings & Audit", icon: Settings },
    ],
  },
  {
    id: "platform",
    label: "Platform Admin",
    items: [
      { href: "/platform-admin", label: "Platform Overview", icon: ShieldCheck },
      { href: "/platform-admin/companies", label: "Companies", icon: Building2 },
      { href: "/platform-admin/registrations", label: "Registrations", icon: ClipboardCheck },
      { href: "/platform-admin/subscriptions", label: "Subscriptions", icon: CreditCard },
      { href: "/platform-admin/system-health", label: "System Health", icon: Activity },
      { href: "/platform-admin/audit-logs", label: "Platform Audit", icon: FileCheck2 },
    ],
  },
];

const ALL_NAV = NAV_GROUPS.flatMap((g) => g.items);

const QUICK_LINKS = [
  { label: "New Quotation", href: "/sales/quotations", icon: FileText },
  { label: "New Partner", href: "/partners", icon: Users },
  { label: "New Product", href: "/products", icon: Package },
  { label: "Plan Shipment", href: "/shipments", icon: Ship },
  { label: "New Purchase Order", href: "/purchasing", icon: ShoppingCart },
  { label: "Record Payment / LC", href: "/finance", icon: Wallet },
];

interface NotificationItem {
  id: string;
  title: string;
  message: string;
  level: string;
  is_read: boolean;
  created_at: string;
}

export function AppShell({ children }: { children: React.ReactNode }) {
  const { user, loading, logout } = useAuth();
  const pathname = usePathname();
  const router = useRouter();
  const [drawerOpen, setDrawerOpen] = useState(false);
  const [collapsed, setCollapsed] = useState(false);
  const [dark, setDark] = useState(false);
  const [cmdOpen, setCmdOpen] = useState(false);
  const [cmdQuery, setCmdQuery] = useState("");
  const [liveResults, setLiveResults] = useState<{ type: string; title: string; subtitle: string; href: string }[]>([]);
  const [notifOpen, setNotifOpen] = useState(false);
  const [quickOpen, setQuickOpen] = useState(false);
  const [profileOpen, setProfileOpen] = useState(false);
  const [openGroups, setOpenGroups] = useState<Record<string, boolean>>({});
  const [notifs, setNotifs] = useState<NotificationItem[]>([]);

  useEffect(() => {
    if (!loading && !user) router.replace("/login");
  }, [loading, user, router]);

  useEffect(() => {
    const saved = typeof window !== "undefined" ? localStorage.getItem("tdocs-theme") : null;
    if (saved === "dark") {
      setDark(true);
      document.documentElement.classList.add("dark");
    }
    const savedCol = typeof window !== "undefined" ? localStorage.getItem("tdocs-sidebar") : null;
    if (savedCol === "collapsed") setCollapsed(true);

    // Default all sidebar groups closed; restore saved open groups and keep active page's group visible
    let initial: Record<string, boolean> = {};
    try {
      const raw = typeof window !== "undefined" ? localStorage.getItem("tdocs-nav-groups") : null;
      if (raw) initial = JSON.parse(raw);
    } catch {
      initial = {};
    }
    const activeGroup = NAV_GROUPS.find((g) =>
      g.items.some((n) => pathname === n.href || (n.href !== "/dashboard" && pathname.startsWith(n.href + "/")))
    );
    if (activeGroup && initial[activeGroup.id] === undefined) {
      initial[activeGroup.id] = true;
    }
    setOpenGroups(initial);
  }, [pathname]);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmdOpen((v) => !v);
      } else if (e.key === "Escape") {
        setCmdOpen(false);
        setNotifOpen(false);
        setQuickOpen(false);
        setProfileOpen(false);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  useEffect(() => {
    if (!user) return;
    api
      .getCached<PagedResponse<NotificationItem>>("notifications", 30000)
      .then((d) => setNotifs(unwrapList(d)))
      .catch(() => setNotifs([]));
  }, [user]);

  const unreadCount = notifs.filter((n) => !n.is_read).length;

  const toggleDark = () => {
    const next = !dark;
    setDark(next);
    document.documentElement.classList.toggle("dark", next);
    localStorage.setItem("tdocs-theme", next ? "dark" : "light");
  };

  const toggleCollapsed = () => {
    const next = !collapsed;
    setCollapsed(next);
    localStorage.setItem("tdocs-sidebar", next ? "collapsed" : "expanded");
  };

  const toggleGroup = (id: string) => {
    setOpenGroups((prev) => {
      const next = { ...prev, [id]: !prev[id] };
      try {
        localStorage.setItem("tdocs-nav-groups", JSON.stringify(next));
      } catch {
        // ignore storage errors
      }
      return next;
    });
  };

  const activeNav = useMemo(
    () => ALL_NAV.find((n) => pathname === n.href || (n.href !== "/dashboard" && pathname.startsWith(n.href + "/"))),
    [pathname]
  );

  useEffect(() => {
    if (!cmdOpen || cmdQuery.trim().length < 2) {
      setLiveResults([]);
      return;
    }
    const timer = setTimeout(() => {
      api
        .get<{ results: { type: string; title: string; subtitle: string; href: string }[] }>(
          `search?q=${encodeURIComponent(cmdQuery.trim())}`
        )
        .then((d) => setLiveResults(d.results || []))
        .catch(() => setLiveResults([]));
    }, 180);
    return () => clearTimeout(timer);
  }, [cmdOpen, cmdQuery]);

  const cmdMatches = useMemo(() => {
    const q = cmdQuery.trim().toLowerCase();
    return ALL_NAV.filter((n) => !q || n.label.toLowerCase().includes(q) || n.href.toLowerCase().includes(q));
  }, [cmdQuery]);

  if (loading) {
    return (
      <div className="flex min-h-screen items-center justify-center bg-[#f6f8fc] p-6 dark:bg-[#090d16]">
        <div className="w-full max-w-md">
          <LoadingState label="Preparing your workspace..." />
        </div>
      </div>
    );
  }

  if (!user) return null;

  const initials = (user.name || user.email || "U")
    .split(/\s+/)
    .map((s) => s[0])
    .join("")
    .slice(0, 2)
    .toUpperCase();

  const renderSidebarContent = (isMobile = false) => {
    const narrow = collapsed && !isMobile;
    return (
      <div className="flex h-full flex-col bg-slate-950 text-slate-300">
        {/* Brand Header */}
        <div className={`flex h-16 shrink-0 items-center border-b border-slate-800/80 ${narrow ? "justify-center px-2" : "justify-between px-4"}`}>
          <Link href="/dashboard" className="flex items-center gap-3">
            <div className="flex h-9 w-9 shrink-0 items-center justify-center rounded-xl bg-gradient-to-br from-brand-500 to-indigo-400 text-white shadow-md shadow-brand-500/20">
              <Ship className="h-5 w-5" />
            </div>
            {!narrow && (
              <div className="leading-tight">
                <p className="text-sm font-bold tracking-tight text-white">T Docs 2.0</p>
                <p className="text-[10px] font-medium uppercase tracking-widest text-indigo-300/70">Import–Export ERP</p>
              </div>
            )}
          </Link>
          {isMobile ? (
            <button onClick={() => setDrawerOpen(false)} className="rounded-lg p-1.5 text-slate-400 hover:bg-slate-800 hover:text-white">
              <X className="h-5 w-5" />
            </button>
          ) : (
            !narrow && (
              <button
                onClick={toggleCollapsed}
                className="rounded-lg p-1.5 text-slate-500 hover:bg-slate-800 hover:text-slate-200"
                title="Collapse sidebar"
              >
                <PanelLeftClose className="h-4 w-4" />
              </button>
            )
          )}
        </div>

        {/* Workspace Pill + Quick Jump */}
        {!narrow && (
          <div className="border-b border-slate-800/60 px-3 py-3">
            <div className="flex items-center justify-between gap-2 rounded-xl bg-slate-900/90 px-3 py-2 ring-1 ring-slate-800">
              <div className="flex min-w-0 items-center gap-2">
                <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-400" />
                <span className="truncate text-xs font-medium text-slate-200">{user.company_name || "Workspace"}</span>
              </div>
              {user.plan_name && (
                <span className="shrink-0 rounded-md bg-indigo-500/20 px-1.5 py-0.5 text-[10px] font-semibold text-indigo-300">
                  {user.plan_name}
                </span>
              )}
            </div>
          </div>
        )}

        {/* Navigation Groups */}
        <nav className="flex-1 space-y-3 overflow-y-auto px-3 py-4">
          {NAV_GROUPS.filter((g) => {
            if (g.id === "platform") return Boolean(user.is_superuser || user.is_staff);
            if (g.id === "company") return Boolean(user.role === "company_admin" || user.is_superuser || user.is_staff);
            return true;
          }).map((group) => {
            const visibleItems = group.items.filter(
              (item) => !item.module || user.enabled_modules?.[item.module] !== false
            );
            if (visibleItems.length === 0) return null;
            const isOpen = Boolean(openGroups[group.id]);
            return (
              <div key={group.id}>
                {!narrow && (
                  <button
                    type="button"
                    onClick={() => toggleGroup(group.id)}
                    className="mb-1 flex w-full items-center justify-between px-2.5 py-1 text-[10px] font-semibold uppercase tracking-widest text-slate-500 hover:text-slate-300"
                  >
                    <span>{group.label}</span>
                    {isOpen ? <ChevronDown className="h-3 w-3" /> : <ChevronRight className="h-3 w-3" />}
                  </button>
                )}
                {(narrow || isOpen) && (
                  <div className="space-y-0.5">
                    {visibleItems.map(({ href, label, icon: Icon }) => {
                      const active = pathname === href || (href !== "/dashboard" && pathname.startsWith(href + "/"));
                      return (
                        <Link
                          key={href}
                          href={href}
                          title={narrow ? label : undefined}
                          onClick={() => setDrawerOpen(false)}
                          className={`group relative flex items-center rounded-xl text-[13px] font-medium transition-all ${
                            narrow ? "justify-center p-2.5" : "gap-3 px-3 py-2"
                          } ${
                            active
                              ? "bg-brand-600/20 text-white ring-1 ring-brand-500/40"
                              : "text-slate-400 hover:bg-slate-900 hover:text-slate-100"
                          }`}
                        >
                          {active && !narrow && (
                            <span className="absolute left-0 top-1/2 h-4 w-1 -translate-y-1/2 rounded-r-full bg-brand-400" />
                          )}
                          <Icon className={`h-[17px] w-[17px] shrink-0 ${active ? "text-brand-400" : "text-slate-500 group-hover:text-slate-300"}`} />
                          {!narrow && <span className="truncate">{label}</span>}
                        </Link>
                      );
                    })}
                  </div>
                )}
              </div>
            );
          })}
        </nav>

        {/* Expand button when collapsed */}
        {narrow && !isMobile && (
          <div className="flex justify-center border-t border-slate-800/80 py-2">
            <button
              onClick={toggleCollapsed}
              className="rounded-lg p-2 text-slate-400 hover:bg-slate-800 hover:text-white"
              title="Expand sidebar"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Bottom User Profile Popover Trigger */}
        <div className="relative border-t border-slate-800/80 p-3">
          <button
            type="button"
            onClick={() => setProfileOpen((v) => !v)}
            className={`flex w-full items-center rounded-xl p-2 text-left transition hover:bg-slate-900 ${narrow ? "justify-center" : "gap-2.5"}`}
          >
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-gradient-to-br from-brand-500 to-sky-500 text-xs font-bold text-white">
              {initials}
            </div>
            {!narrow && (
              <>
                <div className="min-w-0 flex-1">
                  <p className="truncate text-xs font-semibold text-white">{user.name || user.email}</p>
                  <p className="truncate text-[11px] capitalize text-slate-400">{(user.role || "").replace(/_/g, " ")}</p>
                </div>
                <ChevronDown className="h-3.5 w-3.5 text-slate-500" />
              </>
            )}
          </button>

          {profileOpen && (
            <div className="absolute bottom-16 left-3 right-3 z-50 min-w-[210px] rounded-xl border border-slate-800 bg-slate-900 p-1.5 text-xs text-slate-200 shadow-pop">
              <div className="border-b border-slate-800 px-3 py-2">
                <p className="truncate font-semibold text-white">{user.email}</p>
                <p className="truncate text-[11px] text-slate-400">{user.company_name}</p>
              </div>
              <Link
                href="/settings"
                onClick={() => { setProfileOpen(false); setDrawerOpen(false); }}
                className="mt-1 flex items-center gap-2 rounded-lg px-3 py-2 hover:bg-slate-800"
              >
                <Settings className="h-3.5 w-3.5 text-slate-400" /> Company & Settings
              </Link>
              <button
                onClick={() => { toggleDark(); setProfileOpen(false); }}
                className="flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left hover:bg-slate-800"
              >
                {dark ? <Sun className="h-3.5 w-3.5 text-amber-400" /> : <Moon className="h-3.5 w-3.5 text-slate-400" />}
                {dark ? "Switch to Light Mode" : "Switch to Dark Mode"}
              </button>
              <button
                onClick={async () => {
                  setProfileOpen(false);
                  await logout();
                  router.replace("/login");
                }}
                className="mt-0.5 flex w-full items-center gap-2 rounded-lg px-3 py-2 text-left text-rose-400 hover:bg-rose-950/50"
              >
                <LogOut className="h-3.5 w-3.5" /> Sign out
              </button>
            </div>
          )}
        </div>
      </div>
    );
  };

  return (
    <div className="flex min-h-screen">
      {/* Persistent Desktop/Laptop Sidebar (visible >= 768px / md) */}
      <aside className={`hidden shrink-0 transition-all duration-200 md:block ${collapsed ? "w-[72px]" : "w-[256px]"}`}>
        <div className="sticky top-0 h-screen">{renderSidebarContent(false)}</div>
      </aside>

      {/* Mobile Drawer (< 768px) */}
      {drawerOpen && (
        <div className="fixed inset-0 z-50 flex md:hidden">
          <div className="fixed inset-0 bg-slate-950/60 backdrop-blur-[2px]" onClick={() => setDrawerOpen(false)} />
          <aside className="relative z-10 w-72 max-w-[85vw]">{renderSidebarContent(true)}</aside>
        </div>
      )}

      {/* Main Content */}
      <div className="flex min-w-0 flex-1 flex-col">
        <header className="sticky top-0 z-30 flex h-16 items-center justify-between gap-4 border-b border-slate-200/80 bg-white/85 px-4 backdrop-blur-md sm:px-6 dark:border-slate-800/80 dark:bg-slate-900/85">
          <div className="flex items-center gap-3">
            <button onClick={() => setDrawerOpen(true)} className="rounded-xl p-2 text-slate-600 hover:bg-slate-100 md:hidden dark:text-slate-300 dark:hover:bg-slate-800">
              <Menu className="h-5 w-5" />
            </button>
            <div className="flex items-center gap-1.5 text-sm">
              <span className="hidden text-slate-400 sm:inline">{user.company_name || "Workspace"}</span>
              <ChevronRight className="hidden h-3.5 w-3.5 text-slate-300 sm:inline" />
              <span className="font-semibold text-slate-900 dark:text-white">{activeNav?.label || "T Docs 2.0"}</span>
            </div>
          </div>

          <div className="flex items-center gap-2">
            {/* Search / Command Palette */}
            <button
              onClick={() => { setCmdOpen(true); setCmdQuery(""); }}
              className="flex items-center gap-2 rounded-xl border border-slate-200 bg-slate-50 px-3 py-1.5 text-xs text-slate-500 transition hover:border-slate-300 hover:bg-white sm:w-52 dark:border-slate-700 dark:bg-slate-800/70 dark:text-slate-400"
            >
              <Search className="h-3.5 w-3.5 shrink-0" />
              <span className="hidden flex-1 text-left sm:inline">Jump to...</span>
              <kbd className="hidden items-center gap-0.5 rounded bg-white px-1.5 py-0.5 text-[10px] font-medium text-slate-400 shadow-sm sm:inline-flex dark:bg-slate-900">
                <Command className="h-2.5 w-2.5" />K
              </kbd>
            </button>

            {/* Quick Create Popover */}
            <div className="relative">
              <button
                onClick={() => { setQuickOpen((v) => !v); setNotifOpen(false); }}
                className="btn-primary px-3 py-1.5 text-xs"
              >
                <Plus className="h-3.5 w-3.5" />
                <span className="hidden sm:inline">Quick Create</span>
              </button>
              {quickOpen && (
                <div className="card absolute right-0 mt-2 w-56 p-1.5 shadow-pop">
                  <p className="px-2.5 py-1.5 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Jump to create</p>
                  {QUICK_LINKS.map(({ label, href, icon: Icon }) => (
                    <Link
                      key={href}
                      href={href}
                      onClick={() => setQuickOpen(false)}
                      className="flex items-center gap-2.5 rounded-lg px-2.5 py-2 text-xs font-medium text-slate-700 hover:bg-brand-50 hover:text-brand-700 dark:text-slate-200 dark:hover:bg-slate-800"
                    >
                      <Icon className="h-3.5 w-3.5 text-slate-400" />
                      {label}
                    </Link>
                  ))}
                </div>
              )}
            </div>

            {/* Notifications Popover */}
            <div className="relative">
              <button
                onClick={() => { setNotifOpen((v) => !v); setQuickOpen(false); }}
                className="relative rounded-xl p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
                title="Notifications"
              >
                <Bell className="h-[18px] w-[18px]" />
                {unreadCount > 0 && (
                  <span className="absolute right-1.5 top-1.5 flex h-2 w-2 rounded-full bg-rose-500 ring-2 ring-white dark:ring-slate-900" />
                )}
              </button>
              {notifOpen && (
                <div className="card absolute right-0 mt-2 w-80 overflow-hidden shadow-pop">
                  <div className="flex items-center justify-between border-b border-slate-100 px-4 py-3 dark:border-slate-800">
                    <span className="text-xs font-semibold">Notifications ({unreadCount} unread)</span>
                    {unreadCount > 0 && (
                      <button
                        className="text-[11px] font-medium text-brand-600 hover:underline"
                        onClick={async () => {
                          await api.post("notifications/read-all");
                          setNotifs(notifs.map((n) => ({ ...n, is_read: true })));
                        }}
                      >
                        Mark all read
                      </button>
                    )}
                  </div>
                  <div className="max-h-72 divide-y divide-slate-100 overflow-y-auto dark:divide-slate-800">
                    {notifs.length === 0 ? (
                      <p className="p-4 text-center text-xs text-slate-400">You&apos;re all caught up.</p>
                    ) : (
                      notifs.slice(0, 8).map((n) => (
                        <div key={n.id} className={`p-3.5 text-xs ${n.is_read ? "opacity-60" : "bg-brand-50/30 dark:bg-brand-950/20"}`}>
                          <p className="font-semibold text-slate-900 dark:text-white">{n.title}</p>
                          <p className="mt-0.5 text-slate-500">{n.message}</p>
                        </div>
                      ))
                    )}
                  </div>
                </div>
              )}
            </div>

            {/* Theme Toggle */}
            <button
              onClick={toggleDark}
              className="rounded-xl p-2 text-slate-500 hover:bg-slate-100 hover:text-slate-900 dark:text-slate-400 dark:hover:bg-slate-800 dark:hover:text-slate-100"
              title="Toggle theme"
            >
              {dark ? <Sun className="h-[18px] w-[18px]" /> : <Moon className="h-[18px] w-[18px]" />}
            </button>
          </div>
        </header>

        <main className="mx-auto w-full max-w-[1440px] flex-1 p-4 sm:p-6 lg:p-8">{children}</main>
      </div>

      {/* Ctrl+K Command Palette */}
      {cmdOpen && (
        <div className="fixed inset-0 z-50 flex items-start justify-center bg-slate-950/50 p-4 pt-[12vh] backdrop-blur-sm" onClick={() => setCmdOpen(false)}>
          <div className="card w-full max-w-lg overflow-hidden shadow-pop" onClick={(e) => e.stopPropagation()}>
            <div className="flex items-center gap-3 border-b border-slate-200 px-4 py-3 dark:border-slate-800">
              <Search className="h-4 w-4 text-slate-400" />
              <input
                autoFocus
                className="flex-1 bg-transparent text-sm text-slate-900 placeholder:text-slate-400 focus:outline-none dark:text-white"
                placeholder="Search modules (e.g. Quotations, Inventory, LC)..."
                value={cmdQuery}
                onChange={(e) => setCmdQuery(e.target.value)}
              />
              <button onClick={() => setCmdOpen(false)} className="rounded bg-slate-100 px-1.5 py-0.5 text-[10px] font-medium text-slate-500 dark:bg-slate-800">ESC</button>
            </div>
            <div className="max-h-80 overflow-y-auto p-2">
              {liveResults.length > 0 && (
                <div className="mb-2">
                  <p className="px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Live Records</p>
                  {liveResults.map((r, idx) => (
                    <button
                      key={`${r.href}-${idx}`}
                      onClick={() => {
                        setCmdOpen(false);
                        router.push(r.href);
                      }}
                      className="flex w-full items-center justify-between gap-3 rounded-xl px-3 py-2 text-left text-sm text-slate-700 hover:bg-brand-50 hover:text-brand-700 dark:text-slate-200 dark:hover:bg-brand-950/50"
                    >
                      <div className="min-w-0">
                        <p className="truncate font-medium">{r.title}</p>
                        <p className="truncate text-[11px] text-slate-400">{r.subtitle}</p>
                      </div>
                      <span className="shrink-0 rounded-md bg-slate-100 px-2 py-0.5 text-[10px] font-semibold text-slate-600 dark:bg-slate-800 dark:text-slate-300">
                        {r.type}
                      </span>
                    </button>
                  ))}
                </div>
              )}
              <p className="px-3 py-1 text-[10px] font-semibold uppercase tracking-wider text-slate-400">Modules</p>
              {cmdMatches.length === 0 && liveResults.length === 0 ? (
                <p className="p-4 text-center text-xs text-slate-400">No matching modules or records.</p>
              ) : (
                cmdMatches.map(({ href, label, icon: Icon }) => (
                  <button
                    key={href}
                    onClick={() => {
                      setCmdOpen(false);
                      router.push(href);
                    }}
                    className="flex w-full items-center gap-3 rounded-xl px-3 py-2 text-left text-sm text-slate-700 hover:bg-brand-50 hover:text-brand-700 dark:text-slate-200 dark:hover:bg-brand-950/50"
                  >
                    <Icon className="h-4 w-4 text-slate-400" />
                    <span className="flex-1 font-medium">{label}</span>
                    <span className="text-[11px] text-slate-400">{href}</span>
                  </button>
                ))
              )}
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
