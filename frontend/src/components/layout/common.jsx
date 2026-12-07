import { Database, Upload } from "lucide-react";
import { Link } from "react-router-dom";
import { useApi, useTask } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { Alert, Progress, Skeleton } from "@/components/ui/misc";
import { accent as accentOf, cn, fmt } from "@/lib/utils";

export function PageHeader({ title, description, actions }) {
  return (
    <div className="mb-5 flex flex-wrap items-end justify-between gap-3">
      <div>
        <h1 className="text-xl font-semibold tracking-tight">{title}</h1>
        <div className="bg-brand mt-1.5 h-1 w-10 rounded-full" aria-hidden />
        {description && <p className="mt-2 text-sm text-text-3">{description}</p>}
      </div>
      {actions && <div className="flex flex-wrap gap-2">{actions}</div>}
    </div>
  );
}

export function EmptyState({ title = "No job data yet", message = "Import a CSV, JSON or Excel file to start analysing.", compact }) {
  const { can } = useAuth();
  return (
    <div className={`flex flex-col items-center justify-center gap-2 text-center ${compact ? "py-6" : "py-12"}`}>
      <span className="rounded-full bg-accent-indigo/10 p-3"><Database className="h-6 w-6 text-accent-indigo" aria-hidden /></span>
      <div className="font-medium">{title}</div>
      <p className="max-w-sm text-sm text-text-3">{message}</p>
      {can("import_data") && !compact && (
        <Link to="/import"><Button className="mt-2"><Upload className="h-4 w-4" /> Import data</Button></Link>
      )}
    </div>
  );
}

export function Stat({ label, value, sub, accent = "indigo", icon: Icon }) {
  const a = accentOf(accent);
  return (
    <Card className="relative overflow-hidden p-4">
      <span className={cn("absolute inset-x-0 top-0 h-0.5", a.bar)} aria-hidden />
      <div className="flex items-start justify-between gap-2">
        <div className="text-xs font-medium text-text-3">{label}</div>
        {Icon && <span className={cn("rounded-md p-1.5", a.soft)}><Icon className={cn("h-4 w-4", a.text)} aria-hidden /></span>}
      </div>
      <div className="mt-1 text-2xl font-semibold tabular">{value}</div>
      {sub && <div className="mt-0.5 text-xs text-text-3">{sub}</div>}
    </Card>
  );
}

export function LoadingBlock({ h = "h-64" }) {
  return <Skeleton className={`w-full ${h}`} />;
}

export function ErrorBlock({ error }) {
  if (!error) return null;
  return <Alert tone="error" title="Something went wrong">{error.message}</Alert>;
}

export function FilterBar({ value, onChange, show = ["category", "country", "date"], extra }) {
  const { data } = useApi("/meta/filters");
  const set = (k) => (v) => onChange({ ...value, [k]: v });
  return (
    <Card className="mb-4 flex flex-wrap items-end gap-3 p-3">
      {show.includes("category") && (
        <div className="w-48"><label className="mb-1 block text-xs text-text-3">Category</label>
          <Select value={value.category} onChange={set("category")} placeholder="All categories"
            options={(data?.categories || []).map((c) => ({ value: c.slug, label: c.name }))} /></div>
      )}
      {show.includes("country") && (
        <div className="w-44"><label className="mb-1 block text-xs text-text-3">Country</label>
          <Select value={value.country} onChange={set("country")} placeholder="All countries"
            options={(data?.countries || []).map((c) => ({ value: c.code, label: `${c.code} (${c.jobs})` }))} /></div>
      )}
      {show.includes("seniority") && (
        <div className="w-36"><label className="mb-1 block text-xs text-text-3">Seniority</label>
          <Select value={value.seniority} onChange={set("seniority")} placeholder="Any" options={data?.seniority || []} /></div>
      )}
      {show.includes("date") && (
        <>
          <div><label className="mb-1 block text-xs text-text-3">From</label>
            <input type="date" className="h-9 rounded-md border border-border bg-surface px-2 text-sm" value={value.date_from || ""} onChange={(e) => set("date_from")(e.target.value)} /></div>
          <div><label className="mb-1 block text-xs text-text-3">To</label>
            <input type="date" className="h-9 rounded-md border border-border bg-surface px-2 text-sm" value={value.date_to || ""} onChange={(e) => set("date_to")(e.target.value)} /></div>
        </>
      )}
      {extra}
      {Object.values(value).some(Boolean) && (
        <Button variant="ghost" size="sm" onClick={() => onChange({})}>Clear filters</Button>
      )}
    </Card>
  );
}

export function TaskProgress({ taskId, onDone, label }) {
  const { data } = useTask(taskId, { onDone });
  if (!taskId) return null;
  if (!data) return <Progress value={0} />;
  return (
    <div className="space-y-1">
      <div className="flex justify-between text-xs text-text-3">
        <span>{label || data.kind}: {data.message || data.status}</span>
        <span className="tabular">{data.progress}%</span>
      </div>
      <Progress value={data.status === "done" ? 100 : data.progress} />
      {data.status === "failed" && <Alert tone="error" title="Task failed">{data.error?.split("\n")[0]}</Alert>}
      {data.status === "queued" && data.message && <p className="text-xs text-text-3">{data.message}</p>}
    </div>
  );
}

export function SkillPicker({ onPick, exclude = [], placeholder = "Add a skill…" }) {
  const [q, setQ] = useStateSafe("");
  const { data } = useApi(q.length >= 1 ? "/skills" : null, { q, page_size: 12 });
  const items = (data?.items || []).filter((s) => !exclude.includes(s.id));
  return (
    <div className="relative">
      <input className="h-9 w-full rounded-md border border-border bg-surface px-3 text-sm" placeholder={placeholder} value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search skills" />
      {q && items.length > 0 && (
        <div className="absolute z-20 mt-1 max-h-60 w-full overflow-auto rounded-md border border-border bg-surface shadow-lg">
          {items.map((s) => (
            <button key={s.id} className="flex w-full justify-between px-3 py-1.5 text-left text-sm hover:bg-surface-2" onClick={() => { onPick(s); setQ(""); }}>
              <span>{s.name}</span><span className="text-xs text-text-3">{s.kind} · {fmt.int(s.jobs)} jobs</span>
            </button>
          ))}
        </div>
      )}
    </div>
  );
}

import { useState as useStateSafe } from "react";
