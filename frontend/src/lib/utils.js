import { clsx } from "clsx";
import { twMerge } from "tailwind-merge";

export function cn(...inputs) {
  return twMerge(clsx(inputs));
}

export const fmt = {
  int: (v) => (v == null ? "—" : Number(v).toLocaleString()),
  pct: (v, d = 1) => (v == null ? "—" : `${Number(v).toFixed(d)}%`),
  money: (v, cur) =>
    v == null ? "—" : new Intl.NumberFormat(undefined, { style: cur && cur.length === 3 ? "currency" : "decimal", currency: cur && cur.length === 3 ? cur : undefined, maximumFractionDigits: 0 }).format(v),
  date: (v) => (v ? new Date(v).toLocaleDateString() : "—"),
  datetime: (v) => (v ? new Date(v).toLocaleString() : "—"),
  bytes: (v) => {
    if (v == null) return "—";
    const u = ["B", "KB", "MB", "GB"];
    let i = 0;
    let n = v;
    while (n >= 1024 && i < u.length - 1) { n /= 1024; i++; }
    return `${n.toFixed(i ? 1 : 0)} ${u[i]}`;
  },
};

export function cleanParams(obj) {
  const out = {};
  Object.entries(obj || {}).forEach(([k, v]) => {
    if (v !== "" && v !== null && v !== undefined && v !== false) out[k] = v;
  });
  return out;
}

export function qs(obj) {
  const p = new URLSearchParams(cleanParams(obj));
  const s = p.toString();
  return s ? `?${s}` : "";
}

export const CATEGORY_SLOTS = { ai: 1, "machine-learning": 2, "data-science": 3, "cloud-computing": 4 };

/** Section accents for UI chrome. Full class strings so Tailwind can see them. */
export const ACCENTS = {
  indigo: { text: "text-accent-indigo", soft: "bg-accent-indigo/10", bar: "bg-accent-indigo", ring: "ring-accent-indigo/25" },
  violet: { text: "text-accent-violet", soft: "bg-accent-violet/10", bar: "bg-accent-violet", ring: "ring-accent-violet/25" },
  teal: { text: "text-accent-teal", soft: "bg-accent-teal/10", bar: "bg-accent-teal", ring: "ring-accent-teal/25" },
  amber: { text: "text-accent-amber", soft: "bg-accent-amber/10", bar: "bg-accent-amber", ring: "ring-accent-amber/25" },
  rose: { text: "text-accent-rose", soft: "bg-accent-rose/10", bar: "bg-accent-rose", ring: "ring-accent-rose/25" },
  sky: { text: "text-accent-sky", soft: "bg-accent-sky/10", bar: "bg-accent-sky", ring: "ring-accent-sky/25" },
  emerald: { text: "text-accent-emerald", soft: "bg-accent-emerald/10", bar: "bg-accent-emerald", ring: "ring-accent-emerald/25" },
  slate: { text: "text-accent-slate", soft: "bg-accent-slate/10", bar: "bg-accent-slate", ring: "ring-accent-slate/25" },
};
export const accent = (name) => ACCENTS[name] || ACCENTS.indigo;
