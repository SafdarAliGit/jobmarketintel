import { AlertTriangle, CheckCircle2, Info, Loader2, X, XCircle } from "lucide-react";
import { useEffect } from "react";
import { cn } from "@/lib/utils";

export function Badge({ className, tone = "neutral", ...p }) {
  const tones = {
    neutral: "bg-surface-2 text-text-2",
    primary: "bg-primary/15 text-primary",
    good: "bg-good/15 text-good",
    warning: "bg-warning/20 text-text",
    danger: "bg-danger/15 text-danger",
    violet: "bg-accent-violet/12 text-accent-violet",
    teal: "bg-accent-teal/12 text-accent-teal",
    sky: "bg-accent-sky/12 text-accent-sky",
    amber: "bg-accent-amber/12 text-accent-amber",
    rose: "bg-accent-rose/12 text-accent-rose",
  };
  return <span className={cn("inline-flex items-center gap-1 rounded px-1.5 py-0.5 text-xs font-medium", tones[tone], className)} {...p} />;
}

const ALERT = {
  info: { icon: Info, cls: "border-primary/30 bg-primary/5" },
  success: { icon: CheckCircle2, cls: "border-good/30 bg-good/5" },
  warning: { icon: AlertTriangle, cls: "border-warning/50 bg-warning/10" },
  error: { icon: XCircle, cls: "border-danger/30 bg-danger/5" },
};

export function Alert({ tone = "info", title, children, className }) {
  const { icon: Icon, cls } = ALERT[tone];
  return (
    <div role={tone === "error" ? "alert" : "status"} className={cn("flex gap-3 rounded-md border p-3 text-sm", cls, className)}>
      <Icon className="mt-0.5 h-4 w-4 shrink-0" aria-hidden />
      <div className="min-w-0">
        {title && <div className="font-medium">{title}</div>}
        {children && <div className="text-text-2">{children}</div>}
      </div>
    </div>
  );
}

export function Spinner({ className }) {
  return <Loader2 className={cn("h-4 w-4 animate-spin", className)} aria-label="Loading" />;
}

export function Skeleton({ className }) {
  return <div className={cn("animate-pulse rounded bg-surface-2", className)} />;
}

export function Progress({ value }) {
  return (
    <div className="h-2 w-full overflow-hidden rounded-full bg-surface-2" role="progressbar" aria-valuenow={value} aria-valuemin={0} aria-valuemax={100}>
      <div className="bg-brand h-full transition-all" style={{ width: `${Math.max(0, Math.min(100, value || 0))}%` }} />
    </div>
  );
}

export function Dialog({ open, onClose, title, children, footer, wide }) {
  useEffect(() => {
    const h = (e) => e.key === "Escape" && onClose && onClose();
    if (open) window.addEventListener("keydown", h);
    return () => window.removeEventListener("keydown", h);
  }, [open, onClose]);
  if (!open) return null;
  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/40 p-4" onMouseDown={(e) => e.target === e.currentTarget && onClose && onClose()}>
      <div role="dialog" aria-modal="true" aria-label={title} className={cn("max-h-[90vh] w-full overflow-auto rounded-lg border border-border bg-surface shadow-xl", wide ? "max-w-3xl" : "max-w-lg")}>
        <div className="flex items-center justify-between border-b border-border p-4">
          <h2 className="font-semibold">{title}</h2>
          <button onClick={onClose} className="rounded p-1 hover:bg-surface-2" aria-label="Close"><X className="h-4 w-4" /></button>
        </div>
        <div className="p-4">{children}</div>
        {footer && <div className="flex justify-end gap-2 border-t border-border p-4">{footer}</div>}
      </div>
    </div>
  );
}

export function Tabs({ tabs, value, onChange }) {
  return (
    <div className="flex flex-wrap gap-1 border-b border-border" role="tablist">
      {tabs.map((t) => (
        <button
          key={t.value}
          role="tab"
          aria-selected={value === t.value}
          onClick={() => onChange(t.value)}
          className={cn("-mb-px border-b-2 px-3 py-2 text-sm", value === t.value ? "border-primary font-medium text-text" : "border-transparent text-text-3 hover:text-text")}
        >
          {t.label}
        </button>
      ))}
    </div>
  );
}

export function Table({ columns, rows, empty = "No data", onRowClick, rowKey = (r, i) => r.id ?? i, dense }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full text-sm">
        <thead>
          <tr className="border-b border-border text-left text-xs text-text-3">
            {columns.map((c) => (
              <th key={c.key} className={cn("px-3 py-2 font-medium", c.align === "right" && "text-right", c.className)}>{c.label}</th>
            ))}
          </tr>
        </thead>
        <tbody>
          {(!rows || rows.length === 0) && (
            <tr><td colSpan={columns.length} className="px-3 py-6 text-center text-text-3">{empty}</td></tr>
          )}
          {rows?.map((r, i) => (
            <tr key={rowKey(r, i)} onClick={onRowClick ? () => onRowClick(r) : undefined}
              className={cn("border-b border-border/60 last:border-0", onRowClick && "cursor-pointer hover:bg-surface-2")}>
              {columns.map((c) => (
                <td key={c.key} className={cn(dense ? "px-3 py-1.5" : "px-3 py-2", c.align === "right" && "text-right tabular", c.className)}>
                  {c.render ? c.render(r) : r[c.key]}
                </td>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function Pagination({ page, pageSize, total, onChange }) {
  const pages = Math.max(1, Math.ceil((total || 0) / pageSize));
  return (
    <div className="flex items-center justify-between px-1 py-2 text-xs text-text-3">
      <span className="tabular">{(total || 0).toLocaleString()} results</span>
      <div className="flex items-center gap-2">
        <button className="rounded border border-border px-2 py-1 disabled:opacity-40" disabled={page <= 1} onClick={() => onChange(page - 1)}>Previous</button>
        <span className="tabular">Page {page} / {pages}</span>
        <button className="rounded border border-border px-2 py-1 disabled:opacity-40" disabled={page >= pages} onClick={() => onChange(page + 1)}>Next</button>
      </div>
    </div>
  );
}
