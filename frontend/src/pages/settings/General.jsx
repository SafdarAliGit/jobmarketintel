import { useEffect, useState } from "react";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Input, Switch, Textarea } from "@/components/ui/form";
import { Alert, Badge, Dialog, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export function General() {
  const { data } = useApi("/settings");
  const [s, setS] = useState(null);
  const [msg, setMsg] = useState(null);
  useEffect(() => { if (data) setS({ local_nlp_enabled: data.local_nlp_enabled, file_import_enabled: data.file_import_enabled, base_currency: data.base_currency, emerging_thresholds: data.emerging_thresholds }); }, [data]);
  const save = useApiMutation(() => api("/settings", { method: "PUT", body: s }), { invalidate: ["/settings"], onSuccess: () => setMsg({ tone: "success", text: "Saved." }), onError: (e) => setMsg({ tone: "error", text: e.message }) });
  if (!s) return null;
  const th = s.emerging_thresholds;
  const setTh = (k) => (e) => setS({ ...s, emerging_thresholds: { ...th, [k]: e.target.value } });
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card><CardHeader><CardTitle>Processing</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <Switch checked={s.local_nlp_enabled} onChange={(v) => setS({ ...s, local_nlp_enabled: v })} label="Local NLP (skill extraction, classification)" />
          <Switch checked={s.file_import_enabled} onChange={(v) => setS({ ...s, file_import_enabled: v })} label="File import" />
          <Field label="Base currency (for salary conversion)" hint="Conversion uses only the exchange rates you enter in the Currency tab."><Input className="w-24" maxLength={3} value={s.base_currency} onChange={(e) => setS({ ...s, base_currency: e.target.value.toUpperCase() })} /></Field>
        </CardContent></Card>
      <Card><CardHeader><CardTitle>Emerging technology detection</CardTitle></CardHeader>
        <CardContent className="grid grid-cols-2 gap-3">
          <Field label="Window (months)"><Input type="number" value={th.window_months} onChange={setTh("window_months")} /></Field>
          <Field label="Minimum support (jobs)"><Input type="number" value={th.min_support} onChange={setTh("min_support")} /></Field>
          <Field label="Min. share increase (pp)"><Input type="number" step="0.1" value={th.min_delta_pp} onChange={setTh("min_delta_pp")} /></Field>
          <Field label="Min. relative growth (0.5 = +50%)"><Input type="number" step="0.1" value={th.min_relative_growth} onChange={setTh("min_relative_growth")} /></Field>
        </CardContent></Card>
      <div className="flex items-center gap-3 lg:col-span-2"><Button onClick={() => save.mutate()}>Save settings</Button>{msg && <Alert tone={msg.tone}>{msg.text}</Alert>}</div>
    </div>
  );
}

export function OnlinePrivacy() {
  const { data } = useApi("/settings");
  const [want, setWant] = useState(null);
  const [report, setReport] = useState(null);
  const [busy, setBusy] = useState(false);
  useEffect(() => { if (data) setWant({ external_ai: data.external_ai_enabled, search_api: data.search_api_enabled, scraping: data.scraping_enabled }); }, [data]);
  const mut = useApiMutation((body) => api("/online/mode", { method: "POST", body }), { invalidate: ["/settings"], onSuccess: setReport, onError: (e) => setReport({ ok: false, items: [{ name: "Error", ok: false, problems: [e.message] }] }) });
  if (!data || !want) return null;
  const run = async (enable) => { setBusy(true); try { await mut.mutateAsync({ enable, ...want }); } finally { setBusy(false); } };
  return (
    <div className="grid gap-4 lg:grid-cols-2">
      <Card><CardHeader><CardTitle>Network access</CardTitle></CardHeader>
        <CardContent className="space-y-4">
          <div className="flex items-center justify-between">
            <div><div className="font-medium">Online mode</div><div className="text-xs text-text-3">Last validated: {fmt.datetime(data.online_validated_at)}</div></div>
            <Badge tone={data.online_mode ? "good" : "neutral"}>{data.online_mode ? "ON" : "OFF"}</Badge>
          </div>
          <div className="space-y-2 border-l-2 border-border pl-4">
            <Switch checked={want.external_ai} onChange={(v) => setWant({ ...want, external_ai: v })} label="External AI APIs" />
            <Switch checked={want.search_api} onChange={(v) => setWant({ ...want, search_api: v })} label="Job search APIs" />
            <Switch checked={want.scraping} onChange={(v) => setWant({ ...want, scraping: v })} label="Web scraping (respects robots.txt and site terms)" />
          </div>
          <p className="text-xs text-text-3">Local Ollama on this computer works in offline mode — only connections to this machine are allowed while offline.</p>
          <div className="flex gap-2">
            <Button onClick={() => run(true)} disabled={busy}>Validate &amp; {data.online_mode ? "apply" : "enable online mode"}</Button>
            {data.online_mode && <Button variant="outline" onClick={() => run(false)} disabled={busy}>Switch to offline mode</Button>}
          </div>
        </CardContent></Card>
      <Card><CardHeader><CardTitle>Validation report</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          {!(report?.items || data.online_validation_report)?.length && <p className="text-sm text-text-3">Run validation to check credentials, endpoints, models and search profiles.</p>}
          {(report?.items || data.online_validation_report || []).map((i, k) => (
            <div key={k} className="text-sm"><span className={i.ok ? "text-good" : "text-danger"}>{i.ok ? "✔" : "✘"}</span> <span className="font-medium">{i.name}</span> <span className="text-xs text-text-3">({i.type})</span>
              {i.problems?.map((p, j) => <div key={j} className="ml-5 text-xs text-text-2">{p}</div>)}</div>))}
          {report && <Alert tone={report.online_mode ? "success" : "warning"}>{report.online_mode ? "Online mode is ON for the selected features." : "Online mode stays OFF until every check passes."}</Alert>}
          <div className="pt-2 text-xs text-text-3">Current network policy: {JSON.stringify(data.network_policy?.features)}</div>
        </CardContent></Card>
    </div>
  );
}

export function Categories() {
  const { data } = useApi("/categories");
  const [edit, setEdit] = useState(null);
  const [err, setErr] = useState(null);
  const save = useApiMutation(() => api(`/categories${edit.slug ? `?slug=${edit.slug}` : ""}`, { method: "POST", body: {
    name: edit.name, is_target: edit.is_target, active: edit.active, keywords: edit.kw.split("\n").map((s) => s.trim()).filter(Boolean),
    title_keywords: edit.tkw.split("\n").map((s) => s.trim()).filter(Boolean) } }), { invalidate: ["/categories", "/meta"], onSuccess: () => setEdit(null), onError: (e) => setErr(e.message) });
  const open = (c) => { setErr(null); setEdit(c ? { ...c, kw: (c.keywords || []).join("\n"), tkw: (c.title_keywords || []).join("\n") } : { name: "", is_target: false, active: true, kw: "", tkw: "" }); };
  return (
    <Card>
      <div className="flex justify-between p-4"><p className="text-sm text-text-3">Keywords drive the rule-based classifier. Once enough jobs have confirmed categories, train the statistical classifier in Administration → NLP.</p>
        <Button onClick={() => open(null)}>Add category</Button></div>
      <Table onRowClick={open} columns={[{ key: "name", label: "Name" }, { key: "slug", label: "Slug" },
        { key: "is_target", label: "Target", render: (r) => r.is_target ? <Badge tone="primary">target</Badge> : "" },
        { key: "active", label: "Active", render: (r) => (r.active ? "yes" : "no") }, { key: "keywords", label: "Keywords", render: (r) => r.keywords.length },
        { key: "jobs", label: "Jobs", align: "right" }]} rows={data || []} />
      <Dialog open={!!edit} onClose={() => setEdit(null)} title={edit?.slug ? `Edit ${edit.name}` : "New category"} wide
        footer={<Button onClick={() => save.mutate()}>Save</Button>}>
        {edit && <div className="space-y-3">
          <Field label="Name"><Input value={edit.name} onChange={(e) => setEdit({ ...edit, name: e.target.value })} /></Field>
          <div className="flex gap-6"><Switch checked={edit.is_target} onChange={(v) => setEdit({ ...edit, is_target: v })} label="Target category (top-10 report)" />
            <Switch checked={edit.active} onChange={(v) => setEdit({ ...edit, active: v })} label="Active" /></div>
          <div className="grid grid-cols-2 gap-3">
            <Field label="Title keywords (one per line, weight ×4)"><Textarea rows={8} value={edit.tkw} onChange={(e) => setEdit({ ...edit, tkw: e.target.value })} /></Field>
            <Field label="Description keywords (one per line)"><Textarea rows={8} value={edit.kw} onChange={(e) => setEdit({ ...edit, kw: e.target.value })} /></Field>
          </div>
          {err && <Alert tone="error">{err}</Alert>}
        </div>}
      </Dialog>
    </Card>
  );
}

export function Currency() {
  const { data } = useApi("/currency-rates");
  const settings = useApi("/settings");
  const [r, setR] = useState({ currency: "", rate_to_base: "", as_of: new Date().toISOString().slice(0, 10) });
  const [err, setErr] = useState(null);
  const save = useApiMutation(() => api("/currency-rates", { method: "POST", body: { ...r, rate_to_base: Number(r.rate_to_base) } }), { invalidate: ["/currency-rates"], onSuccess: () => setR({ ...r, currency: "", rate_to_base: "" }), onError: (e) => setErr(e.message) });
  const del = useApiMutation((c) => api(`/currency-rates/${c}`, { method: "DELETE" }), { invalidate: ["/currency-rates"] });
  const base = settings.data?.base_currency;
  return (
    <Card><CardHeader><CardTitle>Exchange rates to {base}</CardTitle>
      <p className="text-xs text-text-3">Enter rates you trust (e.g. from your finance department). No rates are fetched or assumed — without a rate, salaries stay in their original currency.</p></CardHeader>
      <CardContent className="space-y-3">
        <div className="flex flex-wrap items-end gap-2">
          <Field label="Currency"><Input className="w-24" maxLength={3} value={r.currency} onChange={(e) => setR({ ...r, currency: e.target.value.toUpperCase() })} /></Field>
          <Field label={`1 unit = ? ${base}`}><Input className="w-36" type="number" step="any" value={r.rate_to_base} onChange={(e) => setR({ ...r, rate_to_base: e.target.value })} /></Field>
          <Field label="As of"><Input type="date" value={r.as_of} onChange={(e) => setR({ ...r, as_of: e.target.value })} /></Field>
          <Button onClick={() => save.mutate()}>Save rate</Button>
        </div>
        {err && <Alert tone="error">{err}</Alert>}
        <Table dense rowKey={(x) => x.currency} columns={[{ key: "currency", label: "Currency" }, { key: "rate_to_base", label: `Rate → ${base}`, align: "right" },
          { key: "as_of", label: "As of" }, { key: "source", label: "Source" },
          { key: "x", label: "", render: (x) => <Button size="sm" variant="ghost" onClick={() => del.mutate(x.currency)}>Remove</Button> }]} rows={data || []} empty="No rates entered." />
      </CardContent></Card>
  );
}
