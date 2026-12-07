import { ArrowLeft, ExternalLink, Trash2 } from "lucide-react";
import { useState } from "react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { ErrorBlock, LoadingBlock, SkillPicker } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Select } from "@/components/ui/form";
import { Alert, Badge } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

function highlight(text, skills) {
  if (!text) return null;
  const ev = skills.map((s) => s.evidence).filter(Boolean);
  const parts = text.split(/(\n+)/);
  return parts.map((p, i) => {
    const hit = ev.some((e) => e && p.includes(e.slice(0, Math.min(40, e.length))));
    return <span key={i} className={hit ? "bg-primary/10" : undefined}>{p}</span>;
  });
}

export default function JobDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { can } = useAuth();
  const { data: j, isLoading, error } = useApi(`/jobs/${id}`);
  const meta = useApi("/meta/filters");
  const [msg, setMsg] = useState(null);
  const inv = { invalidate: [`/jobs/${id}`], onError: (e) => setMsg(e.message) };
  const patch = useApiMutation((body) => api(`/jobs/${id}`, { method: "PATCH", body }), inv);
  const add = useApiMutation((skill_id) => api(`/jobs/${id}/skills`, { method: "POST", body: { skill_id } }), inv);
  const rm = useApiMutation((sid) => api(`/jobs/${id}/skills/${sid}`, { method: "DELETE" }), inv);
  const del = useApiMutation(() => api(`/jobs/${id}`, { method: "DELETE" }), { invalidate: ["/jobs"], onSuccess: () => nav("/jobs") });
  const edit = can("edit_jobs");
  if (isLoading) return <LoadingBlock />;
  if (error) return <ErrorBlock error={error} />;
  return (
    <div className="space-y-4">
      <div className="flex items-center justify-between gap-2">
        <Link to="/jobs" className="inline-flex items-center gap-1 text-sm text-text-3 hover:text-text"><ArrowLeft className="h-4 w-4" /> Jobs</Link>
        {edit && <Button variant="ghost" size="sm" onClick={() => confirm("Delete this job permanently?") && del.mutate()}><Trash2 className="h-4 w-4" /> Delete</Button>}
      </div>
      <div>
        <h1 className="text-xl font-semibold">{j.title}</h1>
        <p className="text-sm text-text-2">{[j.company, j.location, j.posted_at && `posted ${fmt.date(j.posted_at)}`, `source: ${j.source}`].filter(Boolean).join(" · ")}
          {j.url && <a href={j.url} target="_blank" rel="noopener noreferrer" className="ml-2 inline-flex items-center gap-1 text-primary">original <ExternalLink className="h-3 w-3" /></a>}</p>
      </div>
      {msg && <Alert tone="error">{msg}</Alert>}
      {j.nlp_status !== "done" && <Alert tone="warning" title={`NLP status: ${j.nlp_status}`}>{j.nlp_error}</Alert>}
      <div className="grid gap-4 lg:grid-cols-3">
        <div className="space-y-4 lg:col-span-1">
          <Card><CardHeader><CardTitle>Classification</CardTitle></CardHeader>
            <CardContent className="space-y-2 text-sm">
              <div className="flex items-center justify-between gap-2"><span className="text-text-3">Category</span>
                {edit ? <Select className="h-8 w-48" value={j.category_slug || ""} placeholder="Uncategorized" onChange={(v) => patch.mutate({ category_slug: v })}
                  options={(meta.data?.categories || []).map((c) => ({ value: c.slug, label: c.name }))} /> : <span>{j.category || "—"}</span>}</div>
              {j.category && <div className="text-xs text-text-3">method: {j.category_method}{j.category_confidence != null ? ` · confidence ${j.category_confidence.toFixed(2)}` : ""}</div>}
              <div className="flex justify-between"><span className="text-text-3">Seniority</span>
                {edit ? <Select className="h-8 w-48" value={j.seniority} onChange={(v) => patch.mutate({ seniority: v })} options={meta.data?.seniority || []} /> : <span>{j.seniority}</span>}</div>
              <div className="flex justify-between"><span className="text-text-3">Experience</span><span>{j.exp_min_years != null ? `${j.exp_min_years}${j.exp_max_years ? `–${j.exp_max_years}` : "+"} yrs` : "—"}</span></div>
              <div className="flex justify-between"><span className="text-text-3">Employment</span><span>{j.employment_type}</span></div>
              <div className="flex justify-between"><span className="text-text-3">Work mode</span><span>{j.remote_type}</span></div>
              <div className="flex justify-between"><span className="text-text-3">Salary</span>
                <span className="text-right">{j.salary ? <>{fmt.money(j.salary.min, j.salary.currency)}{j.salary.max !== j.salary.min ? ` – ${fmt.money(j.salary.max, j.salary.currency)}` : ""} / {j.salary.period}<br /><span className="text-xs text-text-3">{j.salary.method}: “{j.salary.raw_text}”</span></> : "—"}</span></div>
            </CardContent></Card>
          <Card><CardHeader><CardTitle>Extracted skills ({j.skills_detail.length})</CardTitle></CardHeader>
            <CardContent className="space-y-1.5">
              {j.skills_detail.map((s) => (
                <div key={s.id} className="flex items-start justify-between gap-2 text-sm" title={s.evidence}>
                  <div><span className="font-medium">{s.skill}</span>{" "}
                    {s.is_required === true && <Badge tone="primary">required</Badge>}{s.is_required === false && <Badge>nice-to-have</Badge>}
                    <div className="text-xs text-text-3">{s.method} · {s.confidence.toFixed(2)}</div></div>
                  {edit && <button className="text-xs text-text-3 hover:text-danger" onClick={() => rm.mutate(s.skill_id)} aria-label={`Remove ${s.skill}`}>✕</button>}
                </div>
              ))}
              {edit && <div className="pt-2"><SkillPicker onPick={(s) => add.mutate(s.id)} exclude={j.skills_detail.map((s) => s.skill_id)} /></div>}
              {edit && <p className="text-xs text-text-3">Manual corrections are kept when NLP re-runs.</p>}
            </CardContent></Card>
          {j.qualifications.length > 0 && (
            <Card><CardHeader><CardTitle>Qualifications</CardTitle></CardHeader>
              <CardContent className="space-y-1 text-sm">{j.qualifications.map((q) => (
                <div key={q.name}>{q.name}{q.field ? ` — ${q.field}` : ""} {q.is_required === true && <Badge tone="primary">required</Badge>}{q.is_required === false && <Badge>preferred</Badge>}</div>))}
              </CardContent></Card>
          )}
        </div>
        <Card className="lg:col-span-2"><CardHeader><CardTitle>Description</CardTitle></CardHeader>
          <CardContent><div className="whitespace-pre-wrap text-sm leading-relaxed text-text-2">{highlight(j.description, j.skills_detail) || <span className="text-text-3">No description.</span>}</div></CardContent></Card>
      </div>
    </div>
  );
}
