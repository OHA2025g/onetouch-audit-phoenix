import React, { useState, useEffect, useMemo } from "react";
import { NavLink, useLocation, Outlet, useNavigate, Link } from "react-router-dom";
import {
  navForWorkspace,
  resolveWorkspace,
  setStoredWorkspace,
  WORKSPACE_META,
} from "./nav-config";
import { useAuth } from "../lib/auth";
import { api } from "../lib/api";
import {
  ChevronLeft, ChevronRight, ChevronDown, LogOut, Bell, Search, ArrowLeftRight, X,
} from "lucide-react";
import { cn } from "../lib/utils";

function sectionMatchingPath(navSections, pathname) {
  for (const sec of navSections) {
    for (const it of sec.items || []) {
      const p = it.path || "";
      if (!p) continue;
      if (pathname === p || pathname.startsWith(`${p}/`)) return sec.section;
    }
  }
  return navSections[0]?.section ?? null;
}

export default function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const [mobileNavOpen, setMobileNavOpen] = useState(false);
  // Accordion: at most one nav section open at a time (section title or null).
  const [openSection, setOpenSection] = useState(null);
  const { user, logout } = useAuth();
  const nav = useNavigate();
  const location = useLocation();

  const workspaceId = useMemo(
    () => resolveWorkspace(location.pathname),
    [location.pathname],
  );
  const workspaceNav = useMemo(() => navForWorkspace(workspaceId), [workspaceId]);
  const workspaceMeta = WORKSPACE_META[workspaceId] || WORKSPACE_META.workflow;

  // Persist when path implies a workspace (so deep-links stay in the right shell)
  useEffect(() => {
    setStoredWorkspace(workspaceId);
  }, [workspaceId]);

  // Keep only the section that owns the current route open (accordion).
  useEffect(() => {
    setOpenSection(sectionMatchingPath(workspaceNav, location.pathname));
  }, [workspaceId, workspaceNav, location.pathname]);

  const switchWorkspace = () => {
    nav("/workspace");
  };

  return (
    <div className="min-h-screen bg-background text-foreground flex" data-workspace={workspaceId}>
      {mobileNavOpen ? (
        <button
          type="button"
          className="fixed inset-0 z-30 bg-ink/40 md:hidden"
          aria-label="Close navigation overlay"
          onClick={() => setMobileNavOpen(false)}
        />
      ) : null}
      <aside
        className={cn(
          "border-r border-border bg-card transition-all duration-200 sticky top-0 h-screen flex flex-col z-40",
          collapsed ? "w-[64px]" : "w-[268px]",
          "max-md:fixed max-md:inset-y-0 max-md:left-0",
          mobileNavOpen ? "max-md:translate-x-0" : "max-md:-translate-x-full md:translate-x-0",
        )}
        data-testid="app-sidebar"
        data-workspace={workspaceId}
      >
        <div className="px-4 py-5 flex items-center justify-between shrink-0">
          {!collapsed && (
            <div>
              <div className="font-serif-display text-xl leading-none text-ink">OneTouch</div>
              <div className="mono text-[10px] uppercase tracking-[0.18em] text-muted-foreground mt-1.5">Audit · AI</div>
            </div>
          )}
          <button
            data-testid="sidebar-collapse-btn"
            onClick={() => setCollapsed((c) => !c)}
            className="p-1.5 hover:bg-secondary rounded text-muted-foreground"
          >
            {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          </button>
        </div>

        {!collapsed && (
          <div className="px-4 pb-3 border-b border-border mb-2 shrink-0">
            <div className="eyebrow mb-1">Workspace</div>
            <div className="text-[13px] font-medium text-ink leading-snug" data-testid="workspace-label">
              {workspaceMeta.label}
            </div>
            <button
              type="button"
              onClick={switchWorkspace}
              className="mt-2 mono text-[10px] uppercase inline-flex items-center gap-1 text-muted-foreground hover:text-primary transition-colors"
              data-testid="switch-workspace-btn"
            >
              <ArrowLeftRight size={11} /> Switch workspace
            </button>
          </div>
        )}

        <div className="flex-1 min-h-0 overflow-y-auto">
          {!collapsed && <div className="eyebrow px-4 mt-2 mb-2">Navigation</div>}
          <nav className="px-2 pb-4">
            {workspaceNav.map((sec) => (
              <div key={sec.section} className="mb-3">
                {!collapsed && (
                  <button
                    className="w-full flex items-center justify-between px-2 py-1 eyebrow hover:text-foreground"
                    onClick={() =>
                      setOpenSection((current) => (current === sec.section ? null : sec.section))
                    }
                    data-testid={`nav-section-${sec.section.replace(/\s+/g, "-").toLowerCase()}`}
                    aria-expanded={openSection === sec.section}
                  >
                    <span>{sec.section}</span>
                    <ChevronDown
                      size={12}
                      className={cn("transition-transform duration-200", openSection !== sec.section && "-rotate-90")}
                    />
                  </button>
                )}
                {(collapsed || openSection === sec.section) && (
                  <div className="mt-1 space-y-0.5">
                    {sec.items.map((it) => {
                      const Icon = it.icon;
                      return (
                        <NavLink
                          key={it.id}
                          to={it.path}
                          title={it.label}
                          data-testid={`nav-${it.id}`}
                          onClick={() => setMobileNavOpen(false)}
                          className={({ isActive }) =>
                            cn(
                              "flex items-center gap-2.5 px-2.5 py-1.5 text-body-sm text-foreground/80 rounded-sm transition-colors",
                              collapsed && "justify-center",
                              isActive
                                ? "bg-secondary text-ink font-medium nav-active-rail pl-3"
                                : "hover:bg-secondary/70"
                            )
                          }
                        >
                          <Icon size={15} className="shrink-0 text-muted-foreground" aria-hidden />
                          {!collapsed && <span className="truncate">{it.label}</span>}
                          {collapsed && <span className="sr-only">{it.label}</span>}
                        </NavLink>
                      );
                    })}
                  </div>
                )}
              </div>
            ))}
          </nav>
        </div>

        {!collapsed && user && (
          <div className="border-t border-border px-4 py-3 shrink-0 mt-auto bg-card" data-testid="sidebar-signed-in">
            <div className="eyebrow mb-1">Signed in</div>
            <div className="text-sm font-medium text-ink">{user.name}</div>
            <div className="mono text-[10px] uppercase text-muted-foreground">{user.role}</div>
            <button
              onClick={() => {
                logout();
                nav("/login");
              }}
              className="mt-2 mono text-[11px] flex items-center gap-1 text-muted-foreground hover:text-crit transition-colors"
              data-testid="logout-btn"
            >
              <LogOut size={12} /> Sign out
            </button>
          </div>
        )}
      </aside>

      <main className="flex-1 min-w-0 bg-app">
        <TopBar
          workspaceLabel={workspaceMeta.label}
          onOpenNav={() => setMobileNavOpen(true)}
        />
        <div className="px-4 sm:px-6 lg:px-8 py-5 sm:py-6 fade-up max-w-[1600px]">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

function TopBar({ workspaceLabel, onOpenNav }) {
  const { user, switchUser } = useAuth();
  const nav = useNavigate();
  const [users, setUsers] = useState([]);
  const [openSwitch, setOpenSwitch] = useState(false);
  const [searchOpen, setSearchOpen] = useState(false);
  const [notifOpen, setNotifOpen] = useState(false);
  const [searchQ, setSearchQ] = useState("");
  const [searchHits, setSearchHits] = useState([]);
  const [searchBusy, setSearchBusy] = useState(false);
  const [notifs, setNotifs] = useState([]);
  const now = new Date();

  useEffect(() => {
    api.get("/auth/users")
      .then((r) => setUsers(r.data.users || []))
      .catch(() => setUsers([]));
  }, []);

  const loadNotifs = () => {
    api.get("/notifications", { params: { limit: 30 } })
      .then((r) => setNotifs(r.data.items || []))
      .catch(() => setNotifs([]));
  };

  useEffect(() => {
    loadNotifs();
    const t = setInterval(loadNotifs, 60000);
    return () => clearInterval(t);
  }, []);

  useEffect(() => {
    if (!searchOpen) return undefined;
    if ((searchQ || "").trim().length < 2) {
      setSearchHits([]);
      return undefined;
    }
    const handle = setTimeout(() => {
      setSearchBusy(true);
      api.get("/search", { params: { q: searchQ.trim(), limit: 20 } })
        .then((r) => setSearchHits(r.data.items || []))
        .catch(() => setSearchHits([]))
        .finally(() => setSearchBusy(false));
    }, 250);
    return () => clearTimeout(handle);
  }, [searchQ, searchOpen]);

  const unread = notifs.filter((n) => !n.read).length;

  const markAllRead = async () => {
    try {
      await api.post("/notifications/read-all");
      loadNotifs();
    } catch {
      /* ignore */
    }
  };

  return (
    <div className="h-[54px] border-b border-border bg-card/90 backdrop-blur sticky top-0 z-10 flex items-center justify-between px-4 sm:px-6">
      <div className="flex items-center gap-3 sm:gap-4 min-w-0">
        <button
          type="button"
          className="md:hidden p-1.5 border border-border text-muted-foreground hover:text-foreground"
          aria-label="Open navigation"
          data-testid="mobile-nav-open"
          onClick={onOpenNav}
        >
          <ChevronRight size={16} />
        </button>
        <span className="mono text-cta text-accent flex items-center gap-1.5 shrink-0" title="System status">
          <span className="inline-block w-1.5 h-1.5 bg-accent rounded-full pulse-dot" aria-hidden />
          <span className="hidden sm:inline">LIVE</span>
        </span>
        {workspaceLabel && (
          <span className="mono text-eyebrow uppercase tracking-wider text-muted-foreground truncate hidden md:inline" data-testid="topbar-workspace">
            {workspaceLabel}
          </span>
        )}
        <span className="mono text-cta text-muted-foreground uppercase tracking-wider tabular-nums hidden lg:inline">
          {now.toLocaleDateString("en-IN", { weekday: "short", day: "2-digit", month: "short" }).toUpperCase()},{" "}
          {now.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false })} IST
        </span>
      </div>
      <div className="flex items-center gap-3">
        <div className="relative">
          <button
            type="button"
            onClick={() => { setSearchOpen((o) => !o); setNotifOpen(false); }}
            className="mono text-[11px] uppercase text-muted-foreground hover:text-foreground flex items-center gap-1 px-2 py-1 border border-border bg-card hover:border-primary/40 transition-colors"
            data-testid="search-btn"
          >
            <Search size={12} /> Search
          </button>
          {searchOpen && (
            <div
              className="absolute right-0 top-full mt-1 w-[360px] bg-card border border-border shadow-lg z-30"
              data-testid="search-panel"
            >
              <div className="flex items-center gap-2 border-b border-border px-3 py-2">
                <Search size={12} className="text-muted-foreground" />
                <input
                  autoFocus
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Parties, tasks, exceptions…"
                  className="flex-1 text-sm outline-none bg-transparent"
                  data-testid="search-input"
                />
                <button type="button" onClick={() => setSearchOpen(false)} className="text-muted-foreground hover:text-foreground">
                  <X size={14} />
                </button>
              </div>
              <div className="max-h-80 overflow-y-auto">
                {searchBusy && <div className="px-3 py-2 text-xs text-muted-foreground">Searching…</div>}
                {!searchBusy && searchQ.trim().length >= 2 && searchHits.length === 0 && (
                  <div className="px-3 py-2 text-xs text-muted-foreground">No matches</div>
                )}
                {searchHits.map((hit) => (
                  <button
                    key={`${hit.type}-${hit.id}`}
                    type="button"
                    className="w-full text-left px-3 py-2 hover:bg-secondary/70 border-b border-border/60"
                    data-testid={`search-hit-${hit.type}-${hit.id}`}
                    onClick={() => {
                      setSearchOpen(false);
                      nav(hit.href || "/");
                    }}
                  >
                    <div className="mono text-[10px] uppercase text-muted-foreground">{hit.type}</div>
                    <div className="text-sm font-medium truncate text-ink">{hit.title}</div>
                    <div className="text-xs text-muted-foreground truncate">{hit.subtitle}</div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        <div className="relative">
          <button
            type="button"
            onClick={() => { setNotifOpen((o) => !o); setSearchOpen(false); if (!notifOpen) loadNotifs(); }}
            className="p-1.5 hover:bg-secondary text-muted-foreground relative"
            data-testid="notifications-btn"
          >
            <Bell size={14} />
            {unread > 0 && (
              <span className="absolute top-0.5 right-0.5 inline-block w-1.5 h-1.5 bg-crit rounded-full" />
            )}
          </button>
          {notifOpen && (
            <div
              className="absolute right-0 top-full mt-1 w-96 bg-card border border-border shadow-lg z-30"
              data-testid="notifications-panel"
            >
              <div className="flex items-center justify-between px-3 py-2 border-b border-border">
                <span className="eyebrow">Notifications · {unread} unread</span>
                <div className="flex items-center gap-2">
                  <button type="button" onClick={markAllRead} className="mono text-[10px] uppercase text-primary" data-testid="notifications-read-all">
                    Mark all read
                  </button>
                  <Link to="/config/notifications" onClick={() => setNotifOpen(false)} className="mono text-[10px] uppercase text-muted-foreground hover:text-foreground">
                    Open
                  </Link>
                </div>
              </div>
              <div className="max-h-96 overflow-y-auto">
                {notifs.length === 0 && <div className="px-3 py-3 text-xs text-muted-foreground">No notifications</div>}
                {notifs.slice(0, 20).map((n) => (
                  <button
                    key={n.id}
                    type="button"
                    className={cn("w-full text-left px-3 py-2 border-b border-border/60 hover:bg-secondary/70", !n.read && "bg-primary/5")}
                    data-testid={`notif-item-${n.id}`}
                    onClick={async () => {
                      try {
                        if (!n.read) await api.post(`/notifications/${n.id}/read`);
                      } catch { /* ignore */ }
                      loadNotifs();
                      if (n.task_id) {
                        setNotifOpen(false);
                        nav(`/tasks/${n.task_id}`);
                      }
                    }}
                  >
                    <div className="mono text-[10px] uppercase text-muted-foreground">{n.type} · {n.priority}</div>
                    <div className="text-sm text-ink">{n.title}</div>
                  </button>
                ))}
              </div>
            </div>
          )}
        </div>

        {user && (
          <div className="relative">
            <button
              onClick={() => setOpenSwitch((o) => !o)}
              className="flex items-center gap-2 px-2 py-1 border border-border bg-card hover:border-primary/40 transition-colors"
              data-testid="role-switcher-btn"
            >
              <span className="w-6 h-6 bg-primary text-primary-foreground text-[10px] flex items-center justify-center font-medium">
                {user.name
                  .split(" ")
                  .map((x) => x[0])
                  .slice(0, 2)
                  .join("")}
              </span>
              <span className="mono text-[11px] uppercase text-foreground">{user.role}</span>
              <ChevronDown size={12} className="text-muted-foreground" />
            </button>
            {openSwitch && (
              <div
                className="absolute right-0 top-full mt-1 w-80 bg-card border border-border shadow-lg z-20"
                data-testid="role-switcher-menu"
              >
                <div className="eyebrow px-3 py-2 border-b border-border">Demo · Switch user</div>
                <div className="max-h-96 overflow-y-auto">
                  {users.map((u) => (
                    <button
                      key={u.id}
                      onClick={async () => {
                        await switchUser(u.email);
                        setOpenSwitch(false);
                        window.location.reload();
                      }}
                      className={cn(
                        "w-full px-3 py-2 flex items-start gap-3 hover:bg-secondary/70 text-left",
                        u.email === user.email && "bg-secondary"
                      )}
                      data-testid={`switch-user-${u.id}`}
                    >
                      <span className="w-7 h-7 bg-secondary text-foreground text-[10px] flex items-center justify-center mt-0.5 border border-border">
                        {u.name
                          .split(" ")
                          .map((x) => x[0])
                          .slice(0, 2)
                          .join("")}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-medium text-ink">{u.name}</div>
                        <div className="mono text-[10px] text-muted-foreground uppercase">{u.role}</div>
                        <div className="mono text-[10px] text-muted-foreground/80 truncate">{u.email}</div>
                      </div>
                    </button>
                  ))}
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
}
