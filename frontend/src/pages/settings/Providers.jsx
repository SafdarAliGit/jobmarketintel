import { Play, Plus } from "lucide-react";
import { useState } from "react";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { TaskProgress } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Field, Input, Select, Switch, Textarea } from "@/components/ui/form";
import { Alert, Badge, Dialog, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

function TestResult({ r }) {
  if (!r) return null;
  return <Alert tone={r.ok ? "success" : "error"} title={r.ok ? "Connection OK" : "Validation failed"}>{r.problems?.join("; ")}</Alert>;
}

export function AIProviders() {
  const { data } = useApi("/online/ai-providers");
  const cat = useApi("/online/catalog");
  const [edit, setEdit] = useState(null);
  const [test, setTest] = useState(null);
  const [err, setErr] = useState(null);
  const ollama = useApi(edit?.provider === "ollama" ? "/online/ollama-models" : null, { endpoint: edit?.endpoint || "http://127.0.0.1:11434" });
  const save = useApiMutation(() => api(`/online/ai-providers${edit.id ? `?pid=${edit.id}` : ""}`, { method: "POST", body: { ...edit, api_key: edit.new_key === undefined ? null : edit.new_key } }),
    { invalidate: ["/online/ai-providers"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const del = useApiMutation((id) => api(`/online/ai-providers/${id}`, { method: "DELETE" }), { invalidate: ["/online/ai-providers"] });
  const doTest = async (id) => { setTest({ id, r: null }); try { setTest({ id, r: await api(`/online/ai-providers/${id}/test`, { method: "POST" }) }); } catch (e) { setTest({ id, r: { ok: false, problems: [e.message] } }); } };
  const provs = cat.data?.ai_providers || [];
  const open = (p) => { setErr(null); setEdit(p ? { ...p } : { name: "", provider: "ollama", endpoint: "http://127.0.0.1:11434", model: "", timeout_s: 60, max_rpm: 30, enabled: false, is_default: false, use_for_extraction: false }); };
  return (
    <Card>
      <div className="flex items-center justify-between p-4">
        <p className="max-w-2xl text-sm text-text-3">Optional LLM assistance for skill extraction. Local spaCy NLP always runs; LLM suggestions are mapped onto the skill taxonomy and unknown terms go to the review queue.</p>
        <Button onClick={() => open(null)}><Plus className="h-4 w-4" /> Add provider</Button></div>
      <Table columns={[{ key: "name", label: "Name" }, { key: "provider", label: "Provider" }, { key: "endpoint", label: "Endpoint", render: (r) => <span className="text-xs">{r.endpoint || "default"}</span> },
        { key: "model", label: "Model" }, { key: "api_key", label: "Key", render: (r) => r.api_key || "—" },
        { key: "flags", label: "", render: (r) => <div className="flex gap-1">{r.enabled && <Badge tone="good">enabled</Badge>}{r.use_for_extraction && <Badge tone="primary">extraction</Badge>}</div> },
        { key: "a", label: "", render: (r) => <div className="flex justify-end gap-1"><Button size="sm" variant="outline" onClick={() => doTest(r.id)}>Test</Button>
          <Button size="sm" variant="ghost" onClick={() => open(r)}>Edit</Button><Button size="sm" variant="ghost" onClick={() => confirm("Delete provider?") && del.mutate(r.id)}>Delete</Button></div> }]}
        rows={data || []} empty="No AI providers configured (local NLP is always available)." />
      {test && <div className="p-4"><TestResult r={test.r} />{!test.r && <span className="text-sm text-text-3">Testing…</span>}</div>}
      <Dialog open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Edit ${edit.name}` : "New AI provider"} footer={<Button onClick={() => save.mutate()}>Save</Button>}>
        {edit && <div className="space-y-3">
          <Field label="Name"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Provider"><Select value={edit.provider} onChange={(v) => { const p = provs.find((x) => x.key === v); setEdit({ ...edit, provider: v, endpoint: p?.default_endpoint || "", model: p?.default_model || "" }); }}
            options={provs.map((p) => ({ value: p.key, label: p.label }))} /></Field>
          <Field label="Endpoint" hint={edit.provider === "openai_compatible" ? "Base URL including /v1, e.g. https://host/v1" : ""}><Input value={edit.endpoint} onChange={(e) => setEdit({ ...edit, endpoint: e.target.value })} /></Field>
          <Field label="Model">{edit.provider === "ollama" && ollama.data?.models?.length
            ? <Select value={edit.model} onChange={(v) => setEdit({ ...edit, model: v })} placeholder="Select a local model" options={ollama.data.models} />
            : <Input value={edit.model} onChange={(e) => setEdit({ ...edit, model: e.target.value })} />}</Field>
          {edit.provider === "ollama" && ollama.data?.error && <p className="text-xs text-text-3">Ollama not reachable: {ollama.data.error}</p>}
          {edit.provider !== "ollama" && <Field label={`API key ${edit.api_key ? `(stored: ${edit.api_key})` : ""}`} hint="Stored encrypted; never shown again. Leave blank to keep the current key.">
            <Input type="password" autoComplete="off" value={edit.new_key || ""} onChange={(e) => setEdit({ ...edit, new_key: e.target.value })} /></Field>}
          <div className="grid grid-cols-2 gap-3"><Field label="Timeout (s)"><Input type="number" value={edit.timeout_s} onChange={(e) => setEdit({ ...edit, timeout_s: Number(e.target.value) })} /></Field>
            <Field label="Max requests/min"><Input type="number" value={edit.max_rpm} onChange={(e) => setEdit({ ...edit, max_rpm: Number(e.target.value) })} /></Field></div>
          <Switch checked={edit.enabled} onChange={(v) => setEdit({ ...edit, enabled: v })} label="Enabled" />
          <Switch checked={edit.use_for_extraction} onChange={(v) => setEdit({ ...edit, use_for_extraction: v })} label="Use for skill extraction (in addition to local NLP)" />
          {err && <Alert tone="error">{err}</Alert>}
        </div>}
      </Dialog>
    </Card>
  );
}

export function SearchProviders() {
  const { data } = useApi("/online/search-providers");
  const cat = useApi("/online/catalog");
  const [edit, setEdit] = useState(null);
  const [test, setTest] = useState(null);
  const [err, setErr] = useState(null);
  const adapters = cat.data?.search_adapters || [];
  const ad = adapters.find((a) => a.key === edit?.adapter);
  const save = useApiMutation(() => {
    let options = {};
    try { options = edit.options_text ? JSON.parse(edit.options_text) : {}; } catch { throw new Error("Options must be valid JSON"); }
    return api(`/online/search-providers${edit.id ? `?pid=${edit.id}` : ""}`, { method: "POST", body: { name: edit.name, adapter: edit.adapter, endpoint: edit.endpoint,
      credentials: edit.creds, options, timeout_s: edit.timeout_s, max_rpm: edit.max_rpm, enabled: edit.enabled } });
  }, { invalidate: ["/online/search-providers"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const del = useApiMutation((id) => api(`/online/search-providers/${id}`, { method: "DELETE" }), { invalidate: ["/online/search-providers"] });
  const doTest = async (id) => { setTest({ r: null }); try { setTest({ r: await api(`/online/search-providers/${id}/test`, { method: "POST" }) }); } catch (e) { setTest({ r: { ok: false, problems: [e.message] } }); } };
  const open = (p) => { setErr(null); setEdit(p ? { ...p, creds: { ...p.credentials }, options_text: JSON.stringify(p.options || {}, null, 2) }
    : { name: "", adapter: adapters[0]?.key, endpoint: "", creds: {}, options_text: "{}", timeout_s: 30, max_rpm: 10, enabled: false }); };
  return (
    <Card>
      <div className="flex items-center justify-between p-4"><p className="max-w-2xl text-sm text-text-3">Modular job-search adapters. APIs are preferred; HTML collection is opt-in, respects robots.txt and rate limits, and never bypasses anti-bot protection.</p>
        <Button onClick={() => open(null)}><Plus className="h-4 w-4" /> Add provider</Button></div>
      <Table columns={[{ key: "name", label: "Name" }, { key: "adapter", label: "Adapter" }, { key: "feature", label: "Feature", render: (r) => <Badge>{r.feature}</Badge> },
        { key: "max_rpm", label: "Rate limit", render: (r) => `${r.max_rpm}/min` }, { key: "enabled", label: "", render: (r) => r.enabled && <Badge tone="good">enabled</Badge> },
        { key: "last_validated_at", label: "Validated", render: (r) => fmt.datetime(r.last_validated_at) },
        { key: "a", label: "", render: (r) => <div className="flex justify-end gap-1"><Button size="sm" variant="outline" onClick={() => doTest(r.id)}>Test</Button>
          <Button size="sm" variant="ghost" onClick={() => open(r)}>Edit</Button><Button size="sm" variant="ghost" onClick={() => confirm("Delete provider and its profiles?") && del.mutate(r.id)}>Delete</Button></div> }]}
        rows={data || []} empty="No search providers configured." />
      {test && <div className="p-4"><TestResult r={test.r} />{!test.r && <span className="text-sm text-text-3">Testing…</span>}</div>}
      <Dialog wide open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Edit ${edit.name}` : "New search provider"} footer={<Button onClick={() => save.mutate()}>Save</Button>}>
        {edit && <div className="space-y-3">
          <div className="grid grid-cols-2 gap-3"><Field label="Name"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
            <Field label="Adapter"><Select value={edit.adapter} onChange={(v) => setEdit({ ...edit, adapter: v })} options={adapters.map((a) => ({ value: a.key, label: a.label }))} /></Field></div>
          {ad?.terms_note && <Alert tone="info">{ad.terms_note}</Alert>}
          <Field label="Endpoint" hint={ad?.default_endpoint ? `Default: ${ad.default_endpoint}` : ""}><Input value={edit.endpoint} onChange={(e) => setEdit({ ...edit, endpoint: e.target.value })} /></Field>
          {(ad?.required_credentials || []).map((c) => (
            <Field key={c} label={`${c} ${edit.credentials?.[c] ? `(stored: ${edit.credentials[c]})` : ""}`} hint={ad.credential_help?.[c]}>
              <Input type="password" autoComplete="off" value={String(edit.creds[c] || "").startsWith("••••") ? "" : edit.creds[c] || ""} onChange={(e) => setEdit({ ...edit, creds: { ...edit.creds, [c]: e.target.value } })} /></Field>))}
          {ad && Object.keys(ad.option_help || {}).length > 0 && <div className="rounded bg-surface-2 p-2 text-xs text-text-2">{Object.entries(ad.option_help).map(([k, v]) => <div key={k}><b>{k}</b>: {v}</div>)}</div>}
          <Field label="Options (JSON)"><Textarea rows={5} value={edit.options_text} onChange={(e) => setEdit({ ...edit, options_text: e.target.value })} /></Field>
          <div className="grid grid-cols-2 gap-3"><Field label="Timeout (s)"><Input type="number" value={edit.timeout_s} onChange={(e) => setEdit({ ...edit, timeout_s: Number(e.target.value) })} /></Field>
            <Field label="Max requests/min (1–120)"><Input type="number" value={edit.max_rpm} onChange={(e) => setEdit({ ...edit, max_rpm: Number(e.target.value) })} /></Field></div>
          <Switch checked={edit.enabled} onChange={(v) => setEdit({ ...edit, enabled: v })} label="Enabled" />
          {err && <Alert tone="error">{err}</Alert>}
        </div>}
      </Dialog>
    </Card>
  );
}

export function Profiles() {
  const { data } = useApi("/online/profiles");
  const sps = useApi("/online/search-providers");
  const cats = useApi("/categories");
  const runs = useApi("/online/runs", null, { refetchInterval: 5000 });
  const [edit, setEdit] = useState(null);
  const [err, setErr] = useState(null);
  const [task, setTask] = useState(null);
  const split = (s) => (s || "").split(",").map((x) => x.trim()).filter(Boolean);
  const save = useApiMutation(() => api(`/online/profiles${edit.id ? `?pid=${edit.id}` : ""}`, { method: "POST", body: {
    name: edit.name, provider_id: Number(edit.provider_id), keywords: split(edit.kw), countries: split(edit.cc), cities: split(edit.ci), category_ids: edit.category_ids || [],
    date_from: edit.date_from || null, date_to: edit.date_to || null, max_days_old: edit.max_days_old ? Number(edit.max_days_old) : null,
    result_limit: Number(edit.result_limit), schedule_cron: edit.schedule_cron, enabled: edit.enabled } }),
    { invalidate: ["/online/profiles"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const del = useApiMutation((id) => api(`/online/profiles/${id}`, { method: "DELETE" }), { invalidate: ["/online/profiles"] });
  const run = async (id) => { setErr(null); try { setTask((await api(`/online/profiles/${id}/run`, { method: "POST" })).task_id); } catch (e) { setErr(e.message); } };
  const open = (p) => { setErr(null); setEdit(p ? { ...p, kw: p.keywords.join(", "), cc: p.countries.join(", "), ci: p.cities.join(", ") }
    : { name: "", provider_id: sps.data?.[0]?.id, kw: "", cc: "", ci: "", category_ids: [], result_limit: 100, schedule_cron: "", enabled: false }); };
  return (
    <div className="space-y-4">
      <Card>
        <div className="flex items-center justify-between p-4"><p className="text-sm text-text-3">What to search: keywords, places, dates, limits and an optional cron schedule (run by the Job Scraper service).</p>
          <Button onClick={() => open(null)} disabled={!sps.data?.length}><Plus className="h-4 w-4" /> Add profile</Button></div>
        {err && <div className="px-4"><Alert tone="error">{err}</Alert></div>}
        {task && <div className="p-4"><TaskProgress taskId={task} label="Collection" /></div>}
        <Table columns={[{ key: "name", label: "Name" }, { key: "provider", label: "Provider" }, { key: "keywords", label: "Keywords", render: (r) => r.keywords.join(", ") },
          { key: "countries", label: "Countries", render: (r) => r.countries.join(", ") || "any" }, { key: "result_limit", label: "Limit", align: "right" },
          { key: "schedule_cron", label: "Schedule", render: (r) => r.schedule_cron ? <code className="text-xs">{r.schedule_cron}</code> : "manual" },
          { key: "last_run_at", label: "Last run", render: (r) => fmt.datetime(r.last_run_at) },
          { key: "a", label: "", render: (r) => <div className="flex justify-end gap-1"><Button size="sm" variant="outline" onClick={() => run(r.id)}><Play className="h-3.5 w-3.5" /> Run</Button>
            <Button size="sm" variant="ghost" onClick={() => open(r)}>Edit</Button><Button size="sm" variant="ghost" onClick={() => del.mutate(r.id)}>Delete</Button></div> }]}
          rows={data || []} empty="No search profiles." />
      </Card>
      <Card><div className="p-4 text-sm font-semibold">Recent collection runs</div>
        <Table dense columns={[{ key: "started_at", label: "Started", render: (r) => fmt.datetime(r.started_at) }, { key: "profile", label: "Profile" },
          { key: "status", label: "Status", render: (r) => <Badge tone={r.status === "done" ? "good" : r.status === "failed" ? "danger" : "warning"} title={r.error}>{r.status}</Badge> },
          { key: "fetched", label: "Fetched", align: "right" }, { key: "new_jobs", label: "New", align: "right" }, { key: "duplicates", label: "Duplicates", align: "right" },
          { key: "error", label: "Error", render: (r) => <span className="text-xs text-danger">{r.error}</span> }]} rows={runs.data?.items || []} empty="No runs yet." /></Card>
      <Dialog wide open={!!edit} onClose={() => setEdit(null)} title={edit?.id ? `Edit ${edit.name}` : "New search profile"} footer={<Button onClick={() => save.mutate()}>Save</Button>}>
        {edit && <div className="grid grid-cols-2 gap-3">
          <Field label="Name"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <Field label="Provider"><Select value={String(edit.provider_id)} onChange={(v) => setEdit({ ...edit, provider_id: v })} options={(sps.data || []).map((p) => ({ value: String(p.id), label: p.name }))} /></Field>
          <Field label="Keywords (comma separated)" className="col-span-2"><Input value={edit.kw} onChange={(e) => setEdit({ ...edit, kw: e.target.value })} placeholder="machine learning, data scientist, cloud engineer" /></Field>
          <Field label="Countries (ISO codes)"><Input value={edit.cc} onChange={(e) => setEdit({ ...edit, cc: e.target.value })} placeholder="GB, DE, US" /></Field>
          <Field label="Cities"><Input value={edit.ci} onChange={(e) => setEdit({ ...edit, ci: e.target.value })} /></Field>
          <Field label="Posted from"><Input type="date" value={edit.date_from || ""} onChange={(e) => setEdit({ ...edit, date_from: e.target.value })} /></Field>
          <Field label="Posted to"><Input type="date" value={edit.date_to || ""} onChange={(e) => setEdit({ ...edit, date_to: e.target.value })} /></Field>
          <Field label="Max days old"><Input type="number" value={edit.max_days_old || ""} onChange={(e) => setEdit({ ...edit, max_days_old: e.target.value })} /></Field>
          <Field label="Result limit"><Input type="number" value={edit.result_limit} onChange={(e) => setEdit({ ...edit, result_limit: e.target.value })} /></Field>
          <Field label="Schedule (cron, optional)" hint="e.g. 0 6 * * 1 = Mondays 06:00"><Input value={edit.schedule_cron} onChange={(e) => setEdit({ ...edit, schedule_cron: e.target.value })} /></Field>
          <Field label="Categories (for reference)"><select multiple className="h-20 rounded border border-border bg-surface p-1 text-sm" value={(edit.category_ids || []).map(String)}
            onChange={(e) => setEdit({ ...edit, category_ids: [...e.target.selectedOptions].map((o) => Number(o.value)) })}>{(cats.data || []).map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}</select></Field>
          <div className="col-span-2"><Switch checked={edit.enabled} onChange={(v) => setEdit({ ...edit, enabled: v })} label="Enabled (required for scheduled runs)" /></div>
          {err && <Alert className="col-span-2" tone="error">{err}</Alert>}
        </div>}
      </Dialog>
    </div>
  );
}
