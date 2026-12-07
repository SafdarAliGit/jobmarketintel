import { cloneElement, forwardRef, isValidElement, useId } from "react";
import { cn } from "@/lib/utils";

const field = "h-9 w-full rounded-md border border-border bg-surface px-3 text-sm text-text placeholder:text-text-3 focus:outline-none focus:ring-2 focus:ring-ring/40 disabled:opacity-50";

export const Input = forwardRef(function Input({ className, ...p }, ref) {
  return <input ref={ref} className={cn(field, className)} {...p} />;
});

export const Textarea = forwardRef(function Textarea({ className, ...p }, ref) {
  return <textarea ref={ref} className={cn(field, "h-auto min-h-20 py-2 font-mono text-xs", className)} {...p} />;
});

export function Select({ className, options = [], placeholder, value, onChange, ...p }) {
  return (
    <select className={cn(field, "pr-8", className)} value={value ?? ""} onChange={(e) => onChange && onChange(e.target.value)} {...p}>
      {placeholder !== undefined && <option value="">{placeholder}</option>}
      {options.map((o) =>
        typeof o === "string" ? <option key={o} value={o}>{o}</option> : <option key={o.value} value={o.value}>{o.label}</option>,
      )}
    </select>
  );
}

export function Label({ className, ...p }) {
  return <label className={cn("text-xs font-medium text-text-2", className)} {...p} />;
}

export function Field({ label, hint, children, className }) {
  const autoId = useId();
  const child = isValidElement(children) ? children : null;
  const id = child?.props.id || autoId;
  const hintId = hint ? `${id}-hint` : undefined;
  return (
    <div className={cn("flex flex-col gap-1", className)}>
      {label && <Label htmlFor={child ? id : undefined}>{label}</Label>}
      {child ? cloneElement(child, { id, "aria-describedby": hintId }) : children}
      {hint && <p id={hintId} className="text-xs text-text-3">{hint}</p>}
    </div>
  );
}

export function Switch({ checked, onChange, disabled, label, id }) {
  return (
    <label className={cn("inline-flex items-center gap-2 text-sm", disabled ? "opacity-50" : "cursor-pointer")} htmlFor={id}>
      <button
        id={id}
        type="button"
        role="switch"
        aria-checked={!!checked}
        disabled={disabled}
        onClick={() => onChange && onChange(!checked)}
        className={cn("relative h-5 w-9 rounded-full transition-colors", checked ? "bg-primary" : "bg-border")}
      >
        <span className={cn("absolute top-0.5 h-4 w-4 rounded-full bg-white shadow transition-transform", checked ? "translate-x-4" : "translate-x-0.5")} />
      </button>
      {label}
    </label>
  );
}

export function Checkbox({ checked, onChange, label }) {
  return (
    <label className="inline-flex items-center gap-2 text-sm cursor-pointer">
      <input type="checkbox" className="h-4 w-4 accent-[var(--primary)]" checked={!!checked} onChange={(e) => onChange(e.target.checked)} />
      {label}
    </label>
  );
}
