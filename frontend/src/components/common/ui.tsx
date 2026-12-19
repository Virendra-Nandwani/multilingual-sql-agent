import type { ButtonHTMLAttributes, ReactNode } from 'react';
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
  Loader2,
  X,
} from 'lucide-react';
import { cn } from '../../utils/format';
import type { ToastMessage } from '../../context/AppContext';

export function Card({
  className,
  children,
}: {
  className?: string;
  children: ReactNode;
}) {
  return (
    <div
      className={cn(
        'rounded-lg border border-border-subtle bg-surface shadow-card',
        className
      )}
    >
      {children}
    </div>
  );
}

type BadgeVariant = 'neutral' | 'primary' | 'teal' | 'success' | 'warning' | 'error';

const BADGE_CLASSES: Record<BadgeVariant, string> = {
  neutral: 'bg-slate-100 text-slate-700 border-slate-200',
  primary: 'bg-navy-50 text-navy-700 border-navy-100',
  teal: 'bg-teal-soft text-teal-muted border-teal-200',
  success: 'bg-emerald-50 text-emerald-700 border-emerald-200',
  warning: 'bg-amber-50 text-amber-800 border-amber-200',
  error: 'bg-rose-50 text-rose-700 border-rose-200',
};

export function Badge({
  variant = 'neutral',
  className,
  children,
}: {
  variant?: BadgeVariant;
  className?: string;
  children: ReactNode;
}) {
  return (
    <span
      className={cn(
        'inline-flex items-center gap-1 rounded-md border px-2 py-0.5 text-xs font-medium',
        BADGE_CLASSES[variant],
        className
      )}
    >
      {children}
    </span>
  );
}

type ButtonVariant = 'primary' | 'secondary' | 'ghost' | 'danger';
type ButtonSize = 'sm' | 'md';

interface ButtonProps extends ButtonHTMLAttributes<HTMLButtonElement> {
  variant?: ButtonVariant;
  size?: ButtonSize;
  loading?: boolean;
}

const BTN_VARIANTS: Record<ButtonVariant, string> = {
  primary:
    'bg-navy-700 text-white hover:bg-navy-800 border-transparent shadow-sm disabled:bg-slate-300',
  secondary:
    'bg-white text-slate-700 border-border-subtle hover:bg-slate-50 hover:text-slate-900 disabled:text-slate-400',
  ghost:
    'bg-transparent text-slate-600 border-transparent hover:bg-slate-100 hover:text-slate-900 disabled:text-slate-400',
  danger:
    'bg-rose-600 text-white border-transparent hover:bg-rose-700 disabled:bg-rose-300',
};

export function Button({
  variant = 'secondary',
  size = 'md',
  loading = false,
  className,
  disabled,
  children,
  ...props
}: ButtonProps) {
  return (
    <button
      type={props.type ?? 'button'}
      disabled={disabled || loading}
      className={cn(
        'inline-flex items-center justify-center gap-2 rounded-md border font-medium transition-colors disabled:cursor-not-allowed',
        size === 'sm' ? 'px-2.5 py-1.5 text-xs' : 'px-3.5 py-2 text-sm',
        BTN_VARIANTS[variant],
        className
      )}
      {...props}
    >
      {loading && <Loader2 className="h-3.5 w-3.5 animate-spin" />}
      {children}
    </button>
  );
}

export function PageHeader({
  title,
  description,
  actions,
}: {
  title: string;
  description?: string;
  actions?: ReactNode;
}) {
  return (
    <div className="mb-6 flex flex-col gap-3 sm:flex-row sm:items-center sm:justify-between">
      <div>
        <h1 className="text-xl font-semibold tracking-tight text-slate-900">{title}</h1>
        {description && <p className="mt-1 text-sm text-slate-500">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap items-center gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  action,
  className,
}: {
  icon: ReactNode;
  title: string;
  description: string;
  action?: ReactNode;
  className?: string;
}) {
  return (
    <div
      className={cn(
        'flex flex-col items-center justify-center rounded-lg border border-dashed border-border-strong bg-white/70 px-6 py-12 text-center',
        className
      )}
    >
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-slate-100 text-slate-500">
        {icon}
      </div>
      <h3 className="text-sm font-semibold text-slate-900">{title}</h3>
      <p className="mt-1 max-w-md text-xs leading-relaxed text-slate-500">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function Banner({
  variant = 'info',
  title,
  description,
  action,
  className,
}: {
  variant?: 'info' | 'warning' | 'error' | 'success';
  title: string;
  description?: string;
  action?: ReactNode;
  className?: string;
}) {
  const styles = {
    info: {
      wrap: 'border-navy-100 bg-navy-50 text-navy-900',
      icon: <Info className="h-4 w-4 shrink-0 text-navy-700" />,
      sub: 'text-slate-600',
    },
    warning: {
      wrap: 'border-amber-200 bg-amber-50 text-amber-900',
      icon: <AlertTriangle className="h-4 w-4 shrink-0 text-amber-600" />,
      sub: 'text-amber-800',
    },
    error: {
      wrap: 'border-rose-200 bg-rose-50 text-rose-900',
      icon: <AlertCircle className="h-4 w-4 shrink-0 text-rose-600" />,
      sub: 'text-rose-800',
    },
    success: {
      wrap: 'border-emerald-200 bg-emerald-50 text-emerald-900',
      icon: <CheckCircle2 className="h-4 w-4 shrink-0 text-emerald-600" />,
      sub: 'text-emerald-800',
    },
  }[variant];

  return (
    <div
      role={variant === 'error' ? 'alert' : 'status'}
      className={cn(
        'flex flex-col gap-2 rounded-lg border px-4 py-3 sm:flex-row sm:items-center sm:justify-between',
        styles.wrap,
        className
      )}
    >
      <div className="flex items-start gap-2.5">
        <div className="mt-0.5">{styles.icon}</div>
        <div>
          <p className="text-sm font-medium">{title}</p>
          {description && <p className={cn('mt-0.5 text-xs leading-relaxed', styles.sub)}>{description}</p>}
        </div>
      </div>
      {action && <div className="shrink-0 pl-6 sm:pl-0">{action}</div>}
    </div>
  );
}

export function SkeletonBlock({ className }: { className?: string }) {
  return <div className={cn('animate-pulse rounded-md bg-slate-200/70', className)} />;
}

export function ConfirmDialog({
  open,
  title,
  description,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  loading = false,
  danger = false,
  onConfirm,
  onCancel,
}: {
  open: boolean;
  title: string;
  description: string;
  confirmLabel?: string;
  cancelLabel?: string;
  loading?: boolean;
  danger?: boolean;
  onConfirm: () => void;
  onCancel: () => void;
}) {
  if (!open) return null;
  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center bg-slate-900/40 p-4"
      role="dialog"
      aria-modal="true"
      aria-labelledby="confirm-dialog-title"
    >
      <div className="w-full max-w-md rounded-lg border border-border-subtle bg-white p-5 shadow-popover">
        <h3 id="confirm-dialog-title" className="text-base font-semibold text-slate-900">
          {title}
        </h3>
        <p className="mt-2 text-sm text-slate-600">{description}</p>
        <div className="mt-5 flex justify-end gap-2">
          <Button variant="secondary" onClick={onCancel} disabled={loading}>
            {cancelLabel}
          </Button>
          <Button variant={danger ? 'danger' : 'primary'} onClick={onConfirm} loading={loading}>
            {confirmLabel}
          </Button>
        </div>
      </div>
    </div>
  );
}

export function ToastContainer({
  toasts,
  onDismiss,
}: {
  toasts: ToastMessage[];
  onDismiss: (id: string) => void;
}) {
  if (toasts.length === 0) return null;

  return (
    <div
      aria-live="polite"
      className="fixed bottom-4 right-4 z-50 flex w-full max-w-sm flex-col gap-2 px-4 sm:px-0"
    >
      {toasts.map((toast) => {
        const iconMap = {
          success: <CheckCircle2 className="h-4 w-4 text-emerald-600" />,
          error: <AlertCircle className="h-4 w-4 text-rose-600" />,
          warning: <AlertTriangle className="h-4 w-4 text-amber-600" />,
          info: <Info className="h-4 w-4 text-navy-700" />,
        };
        return (
          <div
            key={toast.id}
            className="flex items-start gap-2.5 rounded-lg border border-border-subtle bg-white px-3.5 py-3 shadow-popover"
          >
            <span className="mt-0.5 shrink-0">{iconMap[toast.variant]}</span>
            <div className="min-w-0 flex-1">
              <p className="text-sm font-medium text-slate-900">{toast.title}</p>
              {toast.description && (
                <p className="mt-0.5 text-xs text-slate-500">{toast.description}</p>
              )}
            </div>
            <button
              type="button"
              onClick={() => onDismiss(toast.id)}
              aria-label="Dismiss notification"
              className="rounded p-0.5 text-slate-400 hover:bg-slate-100 hover:text-slate-600"
            >
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        );
      })}
    </div>
  );
}
