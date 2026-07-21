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

export default function AppShell() {
  const [collapsed, setCollapsed] = useState(false);
  const [openSection, setOpenSection] = useState({});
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

  useEffect(() => {
    const obj = {};
    workspaceNav.forEach((s) => {
      obj[s.section] = true;
    });
    setOpenSection(obj);
  }, [workspaceId, workspaceNav]);

  const switchWorkspace = () => {
    nav("/workspace");
  };

  return (
    <div className="min-h-screen bg-white text-slate-900 flex" data-workspace={workspaceId}>
      <aside
        className={cn(
          "border-r border-slate-200 bg-white transition-all duration-200 sticky top-0 h-screen overflow-y-auto",
          collapsed ? "w-[64px]" : "w-[260px]"
        )}
        data-testid="app-sidebar"
        data-workspace={workspaceId}
      >
        <div className="px-4 py-4 flex items-center justify-between">
          {!collapsed && (
            <div>
              <div className="font-serif-display text-lg leading-none">OneTouch</div>
              <div className="mono text-[10px] uppercase tracking-[0.18em] text-slate-500 mt-1">Audit · AI</div>
            </div>
          )}
          <button
            data-testid="sidebar-collapse-btn"
            onClick={() => setCollapsed((c) => !c)}
            className="p-1.5 hover:bg-slate-100 rounded text-slate-500"
          >
            {collapsed ? <ChevronRight size={16} /> : <ChevronLeft size={16} />}
          </button>
        </div>

        {!collapsed && (
          <div className="px-4 pb-3 border-b border-slate-100 mb-2">
            <div className="eyebrow mb-1">Workspace</div>
            <div className="text-[12px] font-medium text-slate-800 leading-snug" data-testid="workspace-label">
              {workspaceMeta.label}
            </div>
            <button
              type="button"
              onClick={switchWorkspace}
              className="mt-2 mono text-[10px] uppercase inline-flex items-center gap-1 text-slate-500 hover:text-blue-700"
              data-testid="switch-workspace-btn"
            >
              <ArrowLeftRight size={11} /> Switch workspace
            </button>
          </div>
        )}

        {!collapsed && <div className="eyebrow px-4 mt-2 mb-2">Navigation</div>}
        <nav className="px-2 pb-6">
          {workspaceNav.map((sec) => (
            <div key={sec.section} className="mb-3">
              {!collapsed && (
                <button
                  className="w-full flex items-center justify-between px-2 py-1 eyebrow hover:text-slate-900"
                  onClick={() => setOpenSection((s) => ({ ...s, [sec.section]: !s[sec.section] }))}
                  data-testid={`nav-section-${sec.section.replace(/\s+/g, "-").toLowerCase()}`}
                >
                  <span>{sec.section}</span>
                  <ChevronDown
                    size={12}
                    className={cn("transition-transform", !openSection[sec.section] && "-rotate-90")}
                  />
                </button>
              )}
              {(collapsed || openSection[sec.section]) && (
                <div className="mt-1 space-y-0.5">
                  {sec.items.map((it) => {
                    const Icon = it.icon;
                    return (
                      <NavLink
                        key={it.id}
                        to={it.path}
                        data-testid={`nav-${it.id}`}
                        className={({ isActive }) =>
                          cn(
                            "flex items-center gap-2.5 px-2 py-1.5 text-[13px] text-slate-700 rounded-sm",
                            collapsed && "justify-center",
                            isActive
                              ? "bg-slate-100 text-slate-900 border-l-2 border-blue-700 -ml-px pl-[7px]"
                              : "hover:bg-slate-50"
                          )
                        }
                      >
                        <Icon size={15} className="shrink-0 text-slate-500" />
                        {!collapsed && <span className="truncate">{it.label}</span>}
                      </NavLink>
                    );
                  })}
                </div>
              )}
            </div>
          ))}
        </nav>
        {!collapsed && user && (
          <div className="border-t border-slate-200 px-4 py-3 sticky bottom-0 bg-white">
            <div className="eyebrow mb-1">Signed in</div>
            <div className="text-sm font-medium">{user.name}</div>
            <div className="mono text-[10px] uppercase text-slate-500">{user.role}</div>
            <button
              onClick={() => {
                logout();
                nav("/login");
              }}
              className="mt-2 mono text-[11px] flex items-center gap-1 text-slate-500 hover:text-red-600"
              data-testid="logout-btn"
            >
              <LogOut size={12} /> Sign out
            </button>
          </div>
        )}
      </aside>

      <main className="flex-1 min-w-0 bg-grid">
        <TopBar workspaceLabel={workspaceMeta.label} />
        <div className="px-8 py-6">
          <Outlet />
        </div>
      </main>
    </div>
  );
}

function TopBar({ workspaceLabel }) {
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
    <div className="h-[52px] border-b border-slate-200 bg-white/80 backdrop-blur sticky top-0 z-10 flex items-center justify-between px-6">
      <div className="flex items-center gap-4">
        <span className="mono text-[11px] text-emerald-700 flex items-center gap-1.5">
          <span className="inline-block w-1.5 h-1.5 bg-emerald-500 rounded-full pulse-dot" /> SYSTEM · LIVE
        </span>
        {workspaceLabel && (
          <span className="mono text-[10px] uppercase tracking-wider text-slate-500 hidden md:inline" data-testid="topbar-workspace">
            {workspaceLabel}
          </span>
        )}
        <span className="mono text-[11px] text-slate-500 uppercase tracking-wider">
          {now.toLocaleDateString("en-IN", { weekday: "short", day: "2-digit", month: "short" }).toUpperCase()},{" "}
          {now.toLocaleTimeString("en-IN", { hour: "2-digit", minute: "2-digit", hour12: false })} IST
        </span>
      </div>
      <div className="flex items-center gap-3">
        <div className="relative">
          <button
            type="button"
            onClick={() => { setSearchOpen((o) => !o); setNotifOpen(false); }}
            className="mono text-[11px] uppercase text-slate-600 hover:text-slate-900 flex items-center gap-1 px-2 py-1 border border-slate-200"
            data-testid="search-btn"
          >
            <Search size={12} /> Search
          </button>
          {searchOpen && (
            <div
              className="absolute right-0 top-full mt-1 w-[360px] bg-white border border-slate-200 shadow-lg z-30"
              data-testid="search-panel"
            >
              <div className="flex items-center gap-2 border-b border-slate-100 px-3 py-2">
                <Search size={12} className="text-slate-400" />
                <input
                  autoFocus
                  value={searchQ}
                  onChange={(e) => setSearchQ(e.target.value)}
                  placeholder="Parties, tasks, exceptions…"
                  className="flex-1 text-sm outline-none"
                  data-testid="search-input"
                />
                <button type="button" onClick={() => setSearchOpen(false)} className="text-slate-400 hover:text-slate-700">
                  <X size={14} />
                </button>
              </div>
              <div className="max-h-80 overflow-y-auto">
                {searchBusy && <div className="px-3 py-2 text-xs text-slate-500">Searching…</div>}
                {!searchBusy && searchQ.trim().length >= 2 && searchHits.length === 0 && (
                  <div className="px-3 py-2 text-xs text-slate-500">No matches</div>
                )}
                {searchHits.map((hit) => (
                  <button
                    key={`${hit.type}-${hit.id}`}
                    type="button"
                    className="w-full text-left px-3 py-2 hover:bg-slate-50 border-b border-slate-50"
                    data-testid={`search-hit-${hit.type}-${hit.id}`}
                    onClick={() => {
                      setSearchOpen(false);
                      nav(hit.href || "/");
                    }}
                  >
                    <div className="mono text-[10px] uppercase text-slate-400">{hit.type}</div>
                    <div className="text-sm font-medium truncate">{hit.title}</div>
                    <div className="text-xs text-slate-500 truncate">{hit.subtitle}</div>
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
            className="p-1.5 hover:bg-slate-100 text-slate-600 relative"
            data-testid="notifications-btn"
          >
            <Bell size={14} />
            {unread > 0 && (
              <span className="absolute top-0.5 right-0.5 inline-block w-1.5 h-1.5 bg-red-500 rounded-full" />
            )}
          </button>
          {notifOpen && (
            <div
              className="absolute right-0 top-full mt-1 w-96 bg-white border border-slate-200 shadow-lg z-30"
              data-testid="notifications-panel"
            >
              <div className="flex items-center justify-between px-3 py-2 border-b border-slate-100">
                <span className="eyebrow">Notifications · {unread} unread</span>
                <div className="flex items-center gap-2">
                  <button type="button" onClick={markAllRead} className="mono text-[10px] uppercase text-blue-700" data-testid="notifications-read-all">
                    Mark all read
                  </button>
                  <Link to="/config/notifications" onClick={() => setNotifOpen(false)} className="mono text-[10px] uppercase text-slate-500 hover:text-slate-900">
                    Open
                  </Link>
                </div>
              </div>
              <div className="max-h-96 overflow-y-auto">
                {notifs.length === 0 && <div className="px-3 py-3 text-xs text-slate-500">No notifications</div>}
                {notifs.slice(0, 20).map((n) => (
                  <button
                    key={n.id}
                    type="button"
                    className={cn("w-full text-left px-3 py-2 border-b border-slate-50 hover:bg-slate-50", !n.read && "bg-blue-50/40")}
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
                    <div className="mono text-[10px] uppercase text-slate-400">{n.type} · {n.priority}</div>
                    <div className="text-sm">{n.title}</div>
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
              className="flex items-center gap-2 px-2 py-1 border border-slate-200 hover:bg-slate-50"
              data-testid="role-switcher-btn"
            >
              <span className="w-6 h-6 bg-slate-900 text-white text-[10px] flex items-center justify-center font-medium">
                {user.name
                  .split(" ")
                  .map((x) => x[0])
                  .slice(0, 2)
                  .join("")}
              </span>
              <span className="mono text-[11px] uppercase text-slate-700">{user.role}</span>
              <ChevronDown size={12} className="text-slate-500" />
            </button>
            {openSwitch && (
              <div
                className="absolute right-0 top-full mt-1 w-80 bg-white border border-slate-200 shadow-lg z-20"
                data-testid="role-switcher-menu"
              >
                <div className="eyebrow px-3 py-2 border-b border-slate-200">Switch User · Demo</div>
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
                        "w-full px-3 py-2 flex items-start gap-3 hover:bg-slate-50 text-left",
                        u.email === user.email && "bg-slate-50"
                      )}
                      data-testid={`switch-user-${u.id}`}
                    >
                      <span className="w-7 h-7 bg-slate-100 text-slate-700 text-[10px] flex items-center justify-center mt-0.5">
                        {u.name
                          .split(" ")
                          .map((x) => x[0])
                          .slice(0, 2)
                          .join("")}
                      </span>
                      <div className="flex-1 min-w-0">
                        <div className="text-sm font-medium">{u.name}</div>
                        <div className="mono text-[10px] text-slate-500 uppercase">{u.role}</div>
                        <div className="mono text-[10px] text-slate-400 truncate">{u.email}</div>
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
