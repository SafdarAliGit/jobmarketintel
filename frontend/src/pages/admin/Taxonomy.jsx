import { Plus } from "lucide-react";
import { useEffect, useState } from "react";
import { Link } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { SkillPicker, TaskProgress } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox, Field, Input, Select, Switch } from "@/components/ui/form";
import { Alert, Badge, Dialog, Pagination, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

const KINDS = ["language", "framework", "library", "platform", "tool", "database", "concept", "methodology", "soft"];

export function Taxonomy() {
  const [q, setQ] = useState("");
  const [kind, setKind] = useState("");
  const [page, setPage] = useState(1);
  const { data } = useApi("/skills", { q, kind, page, page_size: 50, include_inactive: true });
  const cats = useApi("/categories");
  const [edit, setEdit] = useState(null);
  const [err, setErr] = useState(null);
  const [merge, setMerge] = useState(null);
  const open = async (s) => { setErr(null); setEdit(s ? await api(`/skills/${s.id}`) : { name: "", kind: "tool", category_slug: "", active: true, aliases: [] }); };
  const save = useApiMutation(() => api(edit.id ? `/skills/${edit.id}` : "/skills", { method: edit.id ? "PUT" : "POST",
    body: { name: edit.name, kind: edit.kind, category_slug: edit.category_slug || null, active: edit.active, aliases: edit.aliases.filter((a) => a.alias.trim()) } }),
    { invalidate: ["/skills"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const doMerge = useApiMutation((into) => api(`/skills/${merge.id}/merge/${into.id}`, { method: "POST" }), { invalidate: ["/skills"], onSuccess: () => { setMerge(null); setEdit(null); } });
  const setAlias = (i, k, v) => setEdit({ ...edit, aliases: edit.aliases.map((a, j) => (j === i ? { ...a, [k]: v } : a)) });
  return (
    <Card>
      <div className="flex flex-wrap items-center gap-2 p-4">
        <Input className="w-64" placeholder="Search skills or aliases…" value={q} onChange={(e) => { setQ(e.target.value); setPage(1); }} />
        <Select className="w-40" value={kind} onChange={setKind} placeholder="All kinds" options={KINDS} />
        <div className="flex-1" /><span className="text-xs text-text-3">Changes mark processed jobs as “stale” — re-run NLP to apply them.</span>
        <Button onClick={() => open(null)}><Plus className="h-4 w-4" /> Add skill</Button>
      </div>
      <Table dense onRowClick={open} columns={[{ key: "name", label: "Skill" }, { key: "kind", label: "Kind", render: (s) => <Badge>{s.kind}</Badge> },
        { key: "category", label: "Default category" }, { key: "active", label: "", render: (s) => !s.active && <Badge tone="danger">inactive</Badge> },
        { key: "jobs", label: "Jobs", align: "right", render: (s) => fmt.int(s.jobs) }]} rows={data?.items || []} />
      <div className="px-3"><Pagination page={page} pageSize={50} total={data?.total} onChange={setPage} /></div>
      <Dialog wide open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Edit ${edit.name}` : "New skill"}
        footer={<>{edit?.id && <Button variant="outline" onClick={() => setMerge(edit)}>Merge into…</Button>}<Button onClick={() => save.mutate()}>Save</Button></>}>
        {edit && <div className="space-y-3">
          <div className="grid grid-cols-3 gap-3">
            <Field label="Canonical name"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
            <Field label="Kind"><Select value={edit.kind} onChange={(v) => setEdit({ ...edit, kind: v })} options={KINDS} /></Field>
            <Field label="Default category"><Select value={edit.category_slug || ""} onChange={(v) => setEdit({ ...edit, category_slug: v })} placeholder="None" options={(cats.data || []).map((c) => ({ value: c.slug, label: c.name }))} /></Field>
          </div>
          <Switch checked={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label="Active (used for extraction)" />
          <div className="text-sm font-medium">Aliases</div>
          <p className="text-xs text-text-3">Case-sensitive: match exact capitalisation (e.g. “R”, “Go”). Ambiguous: only counted when other technical skills or context words are nearby.</p>
          {edit.aliases.map((a, i) => (
            <div key={i} className="flex items-center gap-3">
              <Input className="w-64" value={a.alias} onChange={(e) => setAlias(i, "alias", e.target.value)} />
              <Checkbox checked={a.case_sensitive} onChange={(v) => setAlias(i, "case_sensitive", v)} label="case-sensitive" />
              <Checkbox checked={a.ambiguous} onChange={(v) => setAlias(i, "ambiguous", v)} label="ambiguous" />
              <button className="text-text-3 hover:text-danger" onClick={() => setEdit({ ...edit, aliases: edit.aliases.filter((_, j) => j !== i) })} aria-label="Remove alias">✕</button>
            </div>))}
          <Button size="sm" variant="outline" onClick={() => setEdit({ ...edit, aliases: [...edit.aliases, { alias: "", case_sensitive: false, ambiguous: false }] })}>Add alias</Button>
          {err && <Alert tone="error">{err}</Alert>}
        </div>}
      </Dialog>
      <Dialog open={!!merge} onClose={() => setMerge(null)} title={`Merge “${merge?.name}” into…`}>
        <p className="mb-2 text-sm text-text-3">All job links and aliases move to the chosen skill; “{merge?.name}” is deleted.</p>
        <SkillPicker exclude={[merge?.id]} onPick={(s) => confirm(`Merge ${merge.name} into ${s.name}?`) && doMerge.mutate(s)} />
      </Dialog>
    </Card>
  );
}

export function Candidates() {
  const [page, setPage] = useState(1);
  const { data } = useApi("/skill-candidates", { page });
  const [err, setErr] = useState(null);
  const act = useApiMutation(({ id, ...body }) => api(`/skill-candidates/${id}`, { method: "POST", body }), { invalidate: ["/skill-candidates", "/skills"], onError: (e) => setErr(e.message) });
  const [mergeFor, setMergeFor] = useState(null);
  return (
    <Card>
      <p className="p-4 text-sm text-text-3">Terms listed in source files or suggested by an LLM that are not in the taxonomy. Nothing becomes a canonical skill without your approval.</p>
      {err && <div className="px-4"><Alert tone="error">{err}</Alert></div>}
      <Table dense columns={[{ key: "term", label: "Term" }, { key: "occurrences", label: "Seen", align: "right" }, { key: "suggestion", label: "Similar skill" },
        { key: "a", label: "", render: (c) => <div className="flex justify-end gap-1">
          <Button size="sm" variant="outline" onClick={() => act.mutate({ id: c.id, action: "approve", kind: "tool" })}>Approve as new</Button>
          <Button size="sm" variant="outline" onClick={() => setMergeFor(c)}>Alias of…</Button>
          <Button size="sm" variant="ghost" onClick={() => act.mutate({ id: c.id, action: "reject" })}>Reject</Button></div> }]}
        rows={data?.items || []} empty="No pending candidates." />
      <div className="px-3"><Pagination page={page} pageSize={50} total={data?.total} onChange={setPage} /></div>
      <Dialog open={!!mergeFor} onClose={() => setMergeFor(null)} title={`Add “${mergeFor?.term}” as an alias of…`}>
        <SkillPicker onPick={(s) => { act.mutate({ id: mergeFor.id, action: "merge", skill_id: s.id }); setMergeFor(null); }} />
      </Dialog>
    </Card>
  );
}

function Annotator({ onSaved }) {
  const [sample, setSample] = useState(null);
  const [job, setJob] = useState(null);
  const [gold, setGold] = useState([]);
  const [err, setErr] = useState(null);
  const next = async () => {
    setErr(null);
    const s = await api("/nlp/annotation-sample");
    setSample(s);
    if (!s.items.length) { setJob(null); return; }
    const j = await api(`/jobs/${s.items[0]}`);
    setJob(j);
    setGold(j.skills_detail.map((x) => x.skill)); // start from predictions; annotator must verify each one
  };
  useEffect(() => { next(); }, []);
  const save = async () => {
    try { await api(`/jobs/${job.id}/annotation`, { method: "PUT", body: { gold_skills: gold } }); onSaved(); next(); } catch (e) { setErr(e.message); }
  };
  if (!sample) return null;
  if (!job) return <p className="text-sm text-text-3">No processed, unannotated jobs left. Annotated so far: {sample.annotated}.</p>;
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <div>
        <div className="mb-1 font-medium"><Link className="text-primary" to={`/jobs/${job.id}`}>{job.title}</Link></div>
        <div className="max-h-96 overflow-auto whitespace-pre-wrap rounded bg-surface-2 p-3 text-xs">{job.description}</div>
      </div>
      <div className="space-y-2">
        <p className="text-xs text-text-3">Read the posting and make this list exactly the skills it truly mentions. Remove wrong predictions, add missed ones. Annotated: {sample.annotated} · remaining: {sample.remaining}</p>
        <div className="flex flex-wrap gap-1">{gold.map((g) => <Badge key={g} tone="primary">{g} <button onClick={() => setGold(gold.filter((x) => x !== g))} aria-label={`Remove ${g}`}>×</button></Badge>)}</div>
        <SkillPicker onPick={(s) => !gold.includes(s.name) && setGold([...gold, s.name])} placeholder="Add a missed skill…" />
        {err && <Alert tone="error">{err}</Alert>}
        <div className="flex gap-2"><Button onClick={save}>Save &amp; next</Button><Button variant="outline" onClick={next}>Skip</Button></div>
      </div>
    </div>
  );
}

export function NLP() {
  const runs = useApi("/nlp/runs", { page_size: 15 }, { refetchInterval: 5000 });
  const [task, setTask] = useState(null);
  const [evalRes, setEvalRes] = useState(null);
  const [err, setErr] = useState(null);
  const [n, setN] = useState(0);
  const start = async (path, body) => { setErr(null); try { setTask((await api(path, { method: "POST", body })).task_id); } catch (e) { setErr(e.message); } };
  const evaluate = async () => { setErr(null); try { setEvalRes(await api("/nlp/evaluate", { method: "POST" })); } catch (e) { setErr(e.message); } };
  return (
    <div className="space-y-4">
      <Card><CardHeader><CardTitle>Processing</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap gap-2">
            <Button onClick={() => start("/nlp/process", { scope: "pending" })}>Process pending / stale jobs</Button>
            <Button variant="outline" onClick={() => confirm("Re-run extraction on ALL jobs? Manual corrections are kept.") && start("/nlp/process", { scope: "all" })}>Re-process all jobs</Button>
            <Button variant="outline" onClick={() => start("/nlp/train-classifier")}>Train category classifier</Button>
          </div>
          <p className="text-xs text-text-3">The classifier trains on jobs whose category came from the source file or was set manually (≥30 jobs, ≥2 categories with ≥5 each). Until then the keyword rules are used.</p>
          {task && <TaskProgress taskId={task} />}
          {err && <Alert tone="error">{err}</Alert>}
        </CardContent></Card>
      <Card><CardHeader><CardTitle>Skill extraction evaluation</CardTitle>
        <p className="text-xs text-text-3">Precision is measured against human-validated labels on your own imported jobs. Annotate a random sample (200–300 jobs recommended), then evaluate.</p></CardHeader>
        <CardContent className="space-y-4">
          <Annotator onSaved={() => setN(n + 1)} />
          <div className="flex items-center gap-3 border-t border-border pt-3"><Button onClick={evaluate}>Evaluate now</Button>
            {evalRes && <span className="text-sm">Precision <b>{fmt.pct(100 * evalRes.precision)}</b> · Recall <b>{fmt.pct(100 * evalRes.recall)}</b> · F1 <b>{evalRes.f1?.toFixed(3)}</b> on {evalRes.jobs} jobs (TP {evalRes.tp}, FP {evalRes.fp}, FN {evalRes.fn})</span>}</div>
          {evalRes && <div className="max-h-72 overflow-auto"><Table dense rowKey={(r) => r.skill} columns={[{ key: "skill", label: "Skill" }, { key: "tp", label: "TP", align: "right" }, { key: "fp", label: "FP", align: "right" }, { key: "fn", label: "FN", align: "right" },
            { key: "precision", label: "Precision", align: "right", render: (r) => (r.precision == null ? "—" : fmt.pct(100 * r.precision)) }, { key: "recall", label: "Recall", align: "right", render: (r) => (r.recall == null ? "—" : fmt.pct(100 * r.recall)) }]} rows={evalRes.per_skill} /></div>}
        </CardContent></Card>
      <Card><CardHeader><CardTitle>Processing history</CardTitle></CardHeader>
        <Table dense columns={[{ key: "started_at", label: "Started", render: (r) => fmt.datetime(r.started_at) }, { key: "kind", label: "Kind" }, { key: "engine", label: "Engine" },
          { key: "status", label: "Status", render: (r) => <Badge tone={r.status === "done" ? "good" : r.status === "failed" ? "danger" : "warning"}>{r.status}</Badge> },
          { key: "items", label: "Items", render: (r) => `${r.items_ok}/${r.items_total}${r.items_failed ? ` (${r.items_failed} failed)` : ""}` },
          { key: "metrics", label: "Metrics", render: (r) => <span className="text-xs text-text-3">{r.metrics?.precision != null ? `P ${(100 * r.metrics.precision).toFixed(1)}% R ${(100 * r.metrics.recall).toFixed(1)}%` : r.metrics?.error || (r.metrics?.cv_f1_macro != null ? `CV F1 ${r.metrics.cv_f1_macro.toFixed(3)}` : "")}</span> }]}
          rows={runs.data?.items || []} /></Card>
    </div>
  );
}
