import { BarChart3, Briefcase, Building2, Cog, DollarSign, FileText, Gauge, Globe2, LogOut, Moon, Network, Shield, Sun, Target, Upload, User, Menu } from "lucide-react";
import { useEffect, useState } from "react";
import { NavLink, Outlet } from "react-router-dom";
import { useApi } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { accent, cn } from "@/lib/utils";

const NAV = [
  { to: "/", label: "Dashboard", icon: Gauge, perm: "view_analytics", end: true, accent: "indigo" },
  { to: "/jobs", label: "Jobs", icon: Briefcase, perm: "view_jobs", accent: "sky" },
  { to: "/skills", label: "Skills & Trends", icon: Network, perm: "view_analytics", accent: "violet" },
  { to: "/skill-gap", label: "Skill Gap", icon: Target, perm: "skill_gap_self", accent: "rose" },
  { to: "/salary", label: "Salary & Experience", icon: DollarSign, perm: "view_analytics", accent: "emerald" },
  { to: "/locations", label: "Locations", icon: Globe2, perm: "view_analytics", accent: "teal" },
  { to: "/import", label: "Import Data", icon: Upload, perm: "import_data", accent: "amber" },
  { to: "/reports", label: "Reports", icon: FileText, perm: "generate_reports", accent: "indigo" },
  { sep: true },
  { to: "/settings", label: "Settings", icon: Cog, perm: "manage_settings", accent: "slate" },
  { to: "/admin", label: "Administration", icon: Shield, perm: "manage_users", alt: "view_audit", accent: "slate" },
  { to: "/users", label: "Students & Users", icon: Building2, perm: "view_org_users", alt: "skill_gap_assigned", hideFor: "manage_users", accent: "slate" },
];

function useThemeToggle() {
  const [theme, setTheme] = useState(() => {
    try { return localStorage.getItem("jmi-theme") || ""; } catch { return ""; }
  });
  useEffect(() => {
    if (theme) document.documentElement.dataset.theme = theme;
    else delete document.documentElement.dataset.theme;
    try { localStorage.setItem("jmi-theme", theme); } catch { /* storage unavailable */ }
  }, [theme]);
  const isDark = theme === "dark" || (!theme && window.matchMedia?.("(prefers-color-scheme: dark)").matches);
  return [isDark, () => setTheme(isDark ? "light" : "dark")];
}

export default function AppShell() {
  const { user, logout, can } = useAuth();
  const [isDark, toggle] = useThemeToggle();
  const [open, setOpen] = useState(false);
  const { data: settings } = useApi("/settings", null, { refetchInterval: 30000 });
  const online = settings?.online_mode;
  const items = NAV.filter((n) => n.sep || ((can(n.perm) || (n.alt && can(n.alt))) && !(n.hideFor && can(n.hideFor))));
  return (
    <div className="flex h-full">
      <aside className={cn("fixed inset-y-0 left-0 z-40 w-60 shrink-0 border-r border-border bg-surface p-3 transition-transform md:static md:translate-x-0", open ? "translate-x-0" : "-translate-x-full")}>
        <div className="mb-5 flex items-center gap-2.5 px-2 py-1">
          <span className="bg-brand flex h-8 w-8 items-center justify-center rounded-lg shadow-sm shadow-accent-violet/30">
            <BarChart3 className="h-4.5 w-4.5 text-white" aria-hidden />
          </span>
          <div>
            <div className="text-sm font-semibold leading-tight">Job Market</div>
            <div className="text-brand text-xs font-medium leading-tight">Intelligence</div>
          </div>
        </div>
        <nav className="flex flex-col gap-0.5" aria-label="Main">
          {items.map((n, i) =>
            n.sep ? <div key={`s${i}`} className="my-2 border-t border-border" /> : (
              <NavLink key={n.to} to={n.to} end={n.end} onClick={() => setOpen(false)}
                className={({ isActive }) => cn("group relative flex items-center gap-2.5 rounded-md px-2 py-1.5 text-sm transition-colors",
                  isActive ? cn(accent(n.accent).soft, "font-medium text-text") : "text-text-2 hover:bg-surface-2 hover:text-text")}>
                {({ isActive }) => (
                  <>
                    {isActive && <span className={cn("absolute inset-y-1.5 -left-3 w-1 rounded-r", accent(n.accent).bar)} aria-hidden />}
                    <n.icon className={cn("h-4 w-4 transition-opacity", accent(n.accent).text, !isActive && "opacity-75 group-hover:opacity-100")} aria-hidden />
                    {n.label}
                  </>
                )}
              </NavLink>
            ))}
        </nav>
      </aside>
      {open && <div className="fixed inset-0 z-30 bg-black/30 md:hidden" onClick={() => setOpen(false)} />}
      <div className="flex min-w-0 flex-1 flex-col">
        <div className="brand-rule" aria-hidden />
        <header className="flex h-14 items-center gap-3 border-b border-border bg-surface px-4">
          <button className="md:hidden" onClick={() => setOpen(true)} aria-label="Open menu"><Menu className="h-5 w-5" /></button>
          <div className="flex-1" />
          <span className={cn("inline-flex items-center gap-1.5 rounded-full px-2.5 py-1 text-xs font-medium", online ? "bg-good/15 text-good" : "bg-surface-2 text-text-2")}
            title={online ? "Online features are enabled" : "No external network requests are made"}>
            <span className={cn("h-2 w-2 rounded-full", online ? "bg-good" : "bg-text-3")} aria-hidden />
            {online ? "Online mode" : "Offline mode"}
          </span>
          <button onClick={toggle} className="rounded p-2 hover:bg-surface-2" aria-label="Toggle dark mode">
            {isDark ? <Sun className="h-4 w-4" /> : <Moon className="h-4 w-4" />}
          </button>
          <NavLink to="/account" className="flex items-center gap-2 rounded px-2 py-1 text-sm hover:bg-surface-2">
            <span className="bg-brand flex h-6 w-6 items-center justify-center rounded-full text-[11px] font-semibold uppercase text-white" aria-hidden>
              {user?.username?.[0] || <User className="h-3.5 w-3.5" />}
            </span>
            <span className="hidden sm:inline">{user?.username}</span>
            <span className="hidden text-xs text-text-3 sm:inline">({user?.role_name || user?.role})</span>
          </NavLink>
          <button onClick={logout} className="rounded p-2 hover:bg-surface-2" aria-label="Sign out" title="Sign out"><LogOut className="h-4 w-4" /></button>
        </header>
        <main className="min-w-0 flex-1 overflow-y-auto p-4 md:p-6"><Outlet /></main>
      </div>
    </div>
  );
}
