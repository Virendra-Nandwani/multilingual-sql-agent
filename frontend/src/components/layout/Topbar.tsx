import { useLocation } from 'react-router-dom';
import { Bell, Database, Menu, User } from 'lucide-react';
import { useHealth } from '../../hooks/useApi';
import { useAppContext } from '../../context/AppContext';
import { NAV_ITEMS } from './Sidebar';
import { Badge } from '../common/ui';

export function Topbar({ onOpenMobile }: { onOpenMobile: () => void }) {
  const { pathname } = useLocation();
  const { data: health, isError, isLoading } = useHealth();
  const { toasts } = useAppContext();

  const currentNav = NAV_ITEMS.find((item) => pathname.startsWith(item.path));
  const pageTitle = currentNav?.label ?? 'Overview';

  const statusVariant = isLoading
    ? 'neutral'
    : isError || !health?.database_connected
      ? 'error'
      : 'success';

  const statusLabel = isLoading
    ? 'Checking API...'
    : isError
      ? 'API Offline'
      : health?.database_connected
        ? 'API Connected'
        : 'DB Disconnected';

  return (
    <header className="sticky top-0 z-20 flex h-14 items-center justify-between border-b border-border-subtle bg-white px-4 lg:px-6">
      <div className="flex items-center gap-3">
        <button
          type="button"
          onClick={onOpenMobile}
          aria-label="Open navigation menu"
          className="rounded-md p-1.5 text-slate-600 hover:bg-slate-100 lg:hidden"
        >
          <Menu className="h-5 w-5" />
        </button>

        <nav aria-label="Breadcrumb" className="flex items-center gap-2 text-sm">
          <span className="hidden text-slate-400 sm:inline">RetailPulse BI</span>
          <span className="hidden text-slate-300 sm:inline">/</span>
          <span className="font-semibold text-slate-900">{pageTitle}</span>
        </nav>
      </div>

      <div className="flex items-center gap-2.5">
        {/* Active Dataset context */}
        {health?.database_name && (
          <div className="hidden items-center gap-1.5 rounded-md border border-border-subtle bg-slate-50 px-2.5 py-1 text-xs text-slate-600 md:flex">
            <Database className="h-3.5 w-3.5 text-slate-400" />
            <span className="max-w-[160px] truncate font-medium text-slate-800">
              {health.database_name}
            </span>
            <span className="text-slate-400">({health.active_dataset_type})</span>
          </div>
        )}

        {/* Backend connection indicator */}
        <Badge variant={statusVariant}>
          <span
            className={`h-1.5 w-1.5 rounded-full ${
              statusVariant === 'success'
                ? 'bg-emerald-500'
                : statusVariant === 'error'
                  ? 'bg-rose-500'
                  : 'bg-slate-400'
            }`}
          />
          {statusLabel}
        </Badge>

        {/* Notifications count (reflects live active toast queue) */}
        <div
          className="relative flex h-8 w-8 items-center justify-center rounded-md border border-border-subtle bg-white text-slate-500"
          title="Recent activity notifications"
          aria-label="Notifications"
        >
          <Bell className="h-4 w-4" />
          {toasts.length > 0 && (
            <span className="absolute -right-1 -top-1 flex h-4 w-4 items-center justify-center rounded-full bg-navy-700 text-[10px] font-semibold text-white">
              {toasts.length}
            </span>
          )}
        </div>

        {/* Profile placeholder (no fake auth) */}
        <div
          className="flex h-8 items-center gap-2 rounded-md border border-border-subtle bg-slate-50 px-2 text-xs text-slate-600"
          title="Local workspace (no authentication configured)"
        >
          <User className="h-3.5 w-3.5 text-slate-500" />
          <span className="hidden sm:inline">Analyst</span>
        </div>
      </div>
    </header>
  );
}
