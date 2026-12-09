import { NavLink, useNavigate } from 'react-router-dom';
import {
  LayoutDashboard,
  Video,
  Bot,
  Calendar,
  CheckSquare,
  FileText,
  Settings,
  X,
  Sparkles,
  LogOut,
  PanelLeftClose,
  PanelLeftOpen,
} from 'lucide-react';
import { useAppStore } from '../../store/useAppStore';
import { useAuthStore } from '../../store/useAuthStore';

const navItems = [
  { label: 'Dashboard', to: '/', icon: LayoutDashboard },
  { label: 'Meetings', to: '/meetings', icon: Video },
  { label: 'AI Assistant', to: '/chat', icon: Bot },
  { label: 'Calendar', to: '/calendar', icon: Calendar },
  { label: 'Tasks', to: '/tasks', icon: CheckSquare },
  { label: 'Notes', to: '/notes', icon: FileText },
  { label: 'Settings', to: '/settings', icon: Settings },
];

export function Sidebar() {
  const navigate = useNavigate();
  const {
    isSidebarOpen,
    setSidebarOpen,
    isSidebarCollapsed,
    toggleSidebarCollapsed,
  } = useAppStore();
  const { user, logout } = useAuthStore();

  const handleLogout = () => {
    setSidebarOpen(false);
    logout();
    navigate('/login', { replace: true });
  };

  const userInitials = (user?.full_name || user?.email || 'U')
    .split(' ')
    .map((n) => n[0])
    .join('')
    .slice(0, 2)
    .toUpperCase();

  return (
    <>
      {isSidebarOpen && (
        <div
          className="fixed inset-0 z-30 bg-slate-950/50 backdrop-blur-xs lg:hidden"
          onClick={() => setSidebarOpen(false)}
          aria-hidden="true"
        />
      )}

      <aside
        className={`fixed inset-y-0 left-0 z-40 flex h-dvh shrink-0 flex-col border-r border-slate-800/80 bg-slate-900 text-slate-100 transition-all duration-200 ease-in-out lg:static lg:translate-x-0 ${
          isSidebarOpen ? 'translate-x-0' : '-translate-x-full'
        } w-60 ${isSidebarCollapsed ? 'lg:w-[72px]' : 'lg:w-60'}`}
      >
        {/* Brand & Collapse Header */}
        <div
          className={`flex h-14 shrink-0 items-center border-b border-slate-800/90 px-3.5 ${
            isSidebarCollapsed ? 'lg:justify-center lg:px-2' : 'justify-between'
          }`}
        >
          <div className="flex items-center gap-2.5 overflow-hidden">
            <div className="flex h-8 w-8 shrink-0 items-center justify-center rounded-lg bg-indigo-600 text-white shadow-sm ring-1 ring-indigo-400/30">
              <Sparkles className="h-4 w-4" />
            </div>
            <div className={`min-w-0 ${isSidebarCollapsed ? 'lg:hidden' : ''}`}>
              <span className="block truncate text-sm font-semibold tracking-tight text-white">
                MeetMind AI
              </span>
              <span className="block truncate text-[10px] font-medium text-slate-400">
                Understand. Organize. Act.
              </span>
            </div>
          </div>

          {/* Mobile Close */}
          <button
            type="button"
            onClick={() => setSidebarOpen(false)}
            className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white lg:hidden"
            aria-label="Close sidebar"
          >
            <X className="h-4 w-4" />
          </button>

          {/* Desktop Collapse/Expand (when expanded) */}
          {!isSidebarCollapsed && (
            <button
              type="button"
              onClick={toggleSidebarCollapsed}
              title="Collapse sidebar"
              aria-label="Collapse sidebar"
              className="hidden rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white lg:inline-flex"
            >
              <PanelLeftClose className="h-4 w-4" />
            </button>
          )}
        </div>

        {/* Desktop Expand Button (when collapsed) */}
        {isSidebarCollapsed && (
          <div className="hidden justify-center border-b border-slate-800/60 py-2 lg:flex">
            <button
              type="button"
              onClick={toggleSidebarCollapsed}
              title="Expand sidebar"
              aria-label="Expand sidebar"
              className="rounded-lg p-1.5 text-slate-400 transition-colors hover:bg-slate-800 hover:text-white"
            >
              <PanelLeftOpen className="h-4 w-4" />
            </button>
          </div>
        )}

        {/* Navigation */}
        <nav
          className="flex-1 space-y-1 overflow-y-auto px-2.5 py-3"
          aria-label="Main Navigation"
        >
          <p
            className={`mb-1.5 px-2.5 text-[10px] font-semibold tracking-wider text-slate-500 uppercase ${
              isSidebarCollapsed ? 'lg:hidden' : ''
            }`}
          >
            Workspace
          </p>
          {navItems.map((item) => {
            const Icon = item.icon;
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === '/'}
                onClick={() => setSidebarOpen(false)}
                title={isSidebarCollapsed ? item.label : undefined}
                aria-label={item.label}
                className={({ isActive }) =>
                  `group relative flex items-center gap-3 rounded-lg px-2.5 py-2 text-sm font-medium transition-all duration-150 ${
                    isSidebarCollapsed ? 'lg:justify-center lg:px-2' : ''
                  } ${
                    isActive
                      ? 'bg-indigo-600 text-white shadow-xs ring-1 ring-indigo-500/50'
                      : 'text-slate-300 hover:bg-slate-800/80 hover:text-white'
                  }`
                }
              >
                <Icon className="h-4 w-4 shrink-0" />
                <span className={`truncate ${isSidebarCollapsed ? 'lg:hidden' : ''}`}>
                  {item.label}
                </span>
                {isSidebarCollapsed && (
                  <span
                    role="tooltip"
                    className="pointer-events-none fixed left-[78px] z-50 hidden rounded-md bg-slate-950 px-2.5 py-1 text-xs font-medium whitespace-nowrap text-white opacity-0 shadow-md ring-1 ring-slate-800 transition-opacity group-hover:opacity-100 lg:block"
                  >
                    {item.label}
                  </span>
                )}
              </NavLink>
            );
          })}
        </nav>

        {/* Bottom User Profile & Workspace Status */}
        <div className="shrink-0 border-t border-slate-800/90 p-2.5 space-y-2">
          {user && (
            <div
              className={`flex items-center rounded-lg border border-slate-800 bg-slate-800/60 p-2 ${
                isSidebarCollapsed ? 'lg:flex-col lg:gap-2' : 'justify-between gap-2'
              }`}
            >
              <div className="flex min-w-0 items-center gap-2.5">
                <div
                  title={isSidebarCollapsed ? `${user.full_name} (${user.email})` : undefined}
                  className="flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-indigo-500/20 text-[11px] font-semibold text-indigo-300 ring-1 ring-indigo-400/30"
                >
                  {userInitials}
                </div>
                <div className={`min-w-0 ${isSidebarCollapsed ? 'lg:hidden' : ''}`}>
                  <p className="truncate text-xs font-medium text-slate-100">
                    {user.full_name}
                  </p>
                  <p className="truncate text-[10px] text-slate-400">
                    {user.email}
                  </p>
                </div>
              </div>
              <button
                type="button"
                onClick={handleLogout}
                title="Sign out"
                aria-label="Sign out"
                className="shrink-0 rounded-md p-1.5 text-slate-400 transition-colors hover:bg-slate-700 hover:text-white"
              >
                <LogOut className="h-3.5 w-3.5" />
              </button>
            </div>
          )}

          <div
            className={`flex items-center rounded-lg bg-slate-800/40 px-2.5 py-1.5 ${
              isSidebarCollapsed ? 'lg:justify-center' : 'justify-between'
            }`}
            title="Local-First Workspace • v0.1.0"
          >
            <div className={isSidebarCollapsed ? 'lg:hidden' : ''}>
              <p className="text-[11px] font-medium text-slate-300">Local-First AI</p>
              <p className="text-[10px] text-slate-400">v0.1.0 • Private</p>
            </div>
            <span className="h-2 w-2 shrink-0 rounded-full bg-emerald-400" />
          </div>
        </div>
      </aside>
    </>
  );
}
