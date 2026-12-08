import { CheckCircle2, FileUp, Trash2, Upload } from "lucide-react";
import { useRef, useState } from "react";
import { Link, useNavigate } from "react-router-dom";
import { api } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { PageHeader, TaskProgress } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox, Field, Input, Select } from "@/components/ui/form";
import { Alert, Badge, Pagination, Spinner, Table } from "@/components/ui/misc";
import { cn, fmt } from "@/lib/utils";

const STEPS = ["Upload", "Map columns", "Validate", "Import & process"];

function Steps({ step }) {
  return (
    <ol className="mb-5 flex flex-wrap gap-2 text-sm">
      {STEPS.map((s, i) => (
        <li key={s} className={cn("flex items-center gap-2 rounded-full px-3 py-1", i === step ? "bg-primary text-primary-fg" : i < step ? "bg-primary/10 text-primary" : "bg-surface-2 text-text-3")}>
          <span className="tabular">{i + 1}</span> {s}
        </li>
      ))}
    </ol>
  );
}

const TRANSFORM_HELP = "Optional, comma separated: trim, lower, strip_html, split:; , date:%d/%m/%Y, date:dayfirst, number, multiply:1000, regex:(\\d+), default:value";

export default function ImportWizard() {
  const nav = useNavigate();
  const fileRef = useRef();
  const [step, setStep] = useState(0);
  const [busy, setBusy] = useState(false);
  const [err, setErr] = useState(null);
  const [prev, setPrev] = useState(null);
  const [options, setOptions] = useState({});
  const [cmap, setCmap] = useState({});
  const [transforms, setTransforms] = useState({});
  const [required, setRequired] = useState(["title"]);
  const [presetId, setPresetId] = useState("");
  const [saveAs, setSaveAs] = useState("");
  const [val, setVal] = useState(null);
  const [batch, setBatch] = useState(null);
  const [errPage, setErrPage] = useState(1);
  const presets = useApi("/import-mappings");
  const history = useApi("/imports", { page_size: 10 }, { refetchInterval: step === 3 ? 3000 : false });
  const { can } = useAuth();
  const delRows = useApiMutation((id) => api(`/imports/${id}`, { method: "DELETE" }), {
    invalidate: ["/imports", "/analytics", "/jobs"],
    onError: (e) => setErr(e.message),
  });
  const removeRows = (b) => {
    if (confirm(`Remove all ${fmt.int(b.rows_imported)} rows imported by #${b.id} (${b.file})? This cannot be undone.`)) delRows.mutate(b.id);
  };

  const wrap = async (fn) => { setBusy(true); setErr(null); try { await fn(); } catch (e) { setErr(e.message); } finally { setBusy(false); } };

  const onFile = (file) => wrap(async () => {
    const fd = new FormData();
    fd.append("file", file);
    const p = await api("/imports/upload", { method: "POST", form: fd });
    setPrev(p);
    setCmap(p.suggested_mapping);
    setOptions({ ...p.info });
    setStep(1);
  });
  const reload = () => wrap(async () => { setPrev(await api(`/imports/${prev.batch_id}/preview`, { method: "POST", body: { options } })); });
  const applyPreset = (id) => {
    setPresetId(id);
    const m = presets.data?.find((x) => String(x.id) === String(id));
    if (!m) return;
    const c = {}, t = {};
    Object.entries(m.column_map).forEach(([k, v]) => { if (typeof v === "string") c[k] = v; else { c[k] = v.column || ""; t[k] = (v.transforms || []).join(", "); } });
    setCmap(c); setTransforms(t); setRequired(m.required_fields); setOptions({ ...options, ...m.options });
  };
  const buildMap = () => {
    const out = {};
    Object.entries(cmap).forEach(([k, col]) => {
      if (!col) return;
      const tr = (transforms[k] || "").split(/,\s*(?=[a-z_]+(?::|$))/).map((s) => s.trim()).filter(Boolean);
      out[k] = tr.length ? { column: col, transforms: tr } : col;
    });
    return out;
  };
  const opts = () => {
    const o = {};
    ["encoding", "delimiter", "sheet", "records_path", "date_format", "source_name", "header_row", "skip_rows"].forEach((k) => {
      if (options[k] !== undefined && options[k] !== "" && !(k === "records_path" && options[k] === "jsonl")) o[k] = options[k];
    });
    return o;
  };
  const validate = () => wrap(async () => {
    setVal(await api(`/imports/${prev.batch_id}/validate`, { method: "POST", body: { column_map: buildMap(), required_fields: required, options: opts() } }));
    setStep(2);
  });
  const commit = () => wrap(async () => {
    setBatch(await api(`/imports/${prev.batch_id}/commit`, { method: "POST", body: { column_map: buildMap(), required_fields: required, options: opts(), save_as: saveAs || null, file_kind: prev.kind } }));
    setStep(3);
  });

  const cols = prev?.columns || [];
  return (
    <div>
      <PageHeader title="Import data" description="Import structured job files (CSV, JSON or Excel). Works fully offline." />
      <Steps step={step} />
      {err && <Alert className="mb-4" tone="error" title="Import problem">{err}</Alert>}

      {step === 0 && (
        <div className="grid gap-4 lg:grid-cols-3">
          <Card className="lg:col-span-2">
            <div onDragOver={(e) => e.preventDefault()} onDrop={(e) => { e.preventDefault(); e.dataTransfer.files[0] && onFile(e.dataTransfer.files[0]); }}
              className="m-4 flex flex-col items-center justify-center gap-3 rounded-lg border-2 border-dashed border-border p-12 text-center">
              {busy ? <Spinner className="h-8 w-8" /> : <FileUp className="h-10 w-10 text-text-3" aria-hidden />}
              <div className="font-medium">Drop a CSV, JSON or XLSX file here</div>
              <div className="text-sm text-text-3">Max 200 MB · the file structure is detected automatically and you map the columns next</div>
              <input ref={fileRef} type="file" accept=".csv,.tsv,.txt,.json,.jsonl,.ndjson,.xlsx,.xlsm" className="hidden" onChange={(e) => e.target.files[0] && onFile(e.target.files[0])} />
              <Button onClick={() => fileRef.current.click()} disabled={busy}><Upload className="h-4 w-4" /> Choose file</Button>
            </div>
          </Card>
          <Card><CardHeader><CardTitle>Recent imports</CardTitle></CardHeader>
            <CardContent className="space-y-2">
              {(history.data?.items || []).length === 0 && <p className="text-sm text-text-3">No imports yet.</p>}
              {(history.data?.items || []).map((b) => (
                <div key={b.id} className="flex items-center gap-1 rounded px-2 py-1 text-sm hover:bg-surface-2">
                  <Link to={`/import/${b.id}`} className="flex min-w-0 flex-1 items-center justify-between gap-2">
                    <span className="truncate">#{b.id} {b.file}</span>
                    <Badge tone={b.status === "done" ? "good" : b.status === "failed" ? "danger" : "warning"}>{b.status}</Badge>
                  </Link>
                  {can("edit_jobs") && b.status === "done" && (
                    <Button variant="ghost" size="icon" className="h-7 w-7 shrink-0 text-danger" title="Remove imported rows" aria-label={`Remove rows imported by #${b.id}`}
                      disabled={delRows.isPending} onClick={() => removeRows(b)}>
                      {delRows.isPending && delRows.variables === b.id ? <Spinner /> : <Trash2 className="h-4 w-4" />}
                    </Button>
                  )}
                </div>
              ))}
            </CardContent></Card>
        </div>
      )}

      {step === 1 && prev && (
        <div className="space-y-4">
          <Card className="p-4">
            <div className="flex flex-wrap items-end gap-3">
              <div className="text-sm"><span className="text-text-3">File type</span> <Badge>{prev.kind}</Badge> · <span className="tabular">{fmt.int(prev.rows_total)}</span> rows · {cols.length} columns</div>
              {prev.kind === "csv" && <>
                <Field label="Encoding"><Input className="w-32" value={options.encoding || ""} onChange={(e) => setOptions({ ...options, encoding: e.target.value })} /></Field>
                <Field label="Delimiter"><Input className="w-20" value={options.delimiter === "\t" ? "\\t" : options.delimiter || ""} onChange={(e) => setOptions({ ...options, delimiter: e.target.value })} /></Field>
              </>}
              {prev.kind === "xlsx" && <Field label="Sheet"><Select className="w-44" value={options.sheet} onChange={(v) => setOptions({ ...options, sheet: v })} options={prev.info.sheets || []} /></Field>}
              {prev.kind === "json" && <Field label="Records path"><Input className="w-44" value={options.records_path || ""} onChange={(e) => setOptions({ ...options, records_path: e.target.value })} /></Field>}
              <Field label="Date format" hint="auto, dayfirst or strftime"><Input className="w-32" value={options.date_format || "auto"} onChange={(e) => setOptions({ ...options, date_format: e.target.value })} /></Field>
              <Field label="Source name"><Input className="w-40" placeholder="File import" value={options.source_name || ""} onChange={(e) => setOptions({ ...options, source_name: e.target.value })} /></Field>
              <Button variant="outline" onClick={reload} disabled={busy}>Re-read file</Button>
              <div className="flex-1" />
              <Field label="Mapping preset"><Select className="w-52" value={presetId} onChange={applyPreset} placeholder="— new mapping —" options={(presets.data || []).map((m) => ({ value: String(m.id), label: m.name }))} /></Field>
            </div>
            {prev.previously_imported?.length > 0 && <Alert className="mt-3" tone="warning">This exact file was already imported (batch #{prev.previously_imported[0].id}). Rows already in the database will be skipped as duplicates.</Alert>}
          </Card>
          <Card>
            <CardHeader><CardTitle>Map file columns to fields</CardTitle>
              <p className="text-xs text-text-3">Suggestions are based on column names — check them. Only “Required” fields must be non-empty for a row to be imported.</p></CardHeader>
            <CardContent>
              <Table dense rowKey={(r) => r.name} columns={[
                { key: "label", label: "Field", render: (r) => <div><div className="font-medium">{r.label}</div><div className="text-xs text-text-3">{r.name} · {r.type}</div></div> },
                { key: "req", label: "Required", render: (r) => <Checkbox checked={required.includes(r.name)} onChange={(c) => setRequired(c ? [...required, r.name] : required.filter((x) => x !== r.name))} label="" /> },
                { key: "col", label: "Source column", render: (r) => <Select className="w-56" value={cmap[r.name] || ""} placeholder="— not mapped —" options={cols} onChange={(v) => setCmap({ ...cmap, [r.name]: v })} /> },
                { key: "tr", label: "Transforms", render: (r) => <Input className="w-64 text-xs" placeholder={r.type === "list" ? "split:;" : ""} title={TRANSFORM_HELP} value={transforms[r.name] || ""} onChange={(e) => setTransforms({ ...transforms, [r.name]: e.target.value })} /> },
                { key: "ex", label: "Sample", className: "hidden xl:table-cell", render: (r) => <span className="line-clamp-1 max-w-xs text-xs text-text-3">{cmap[r.name] ? String(prev.sample[0]?.[cmap[r.name]] ?? "").slice(0, 80) : ""}</span> },
              ]} rows={prev.target_fields} />
            </CardContent>
          </Card>
          <Card><CardHeader><CardTitle>File preview (first {prev.sample.length} rows)</CardTitle></CardHeader>
            <CardContent><div className="max-h-72 overflow-auto"><Table dense columns={cols.slice(0, 12).map((c) => ({ key: c, label: c, render: (r) => <span className="line-clamp-2 max-w-[16rem] text-xs">{String(r[c] ?? "").slice(0, 160)}</span> }))} rows={prev.sample} rowKey={(r, i) => i} /></div></CardContent></Card>
          <div className="flex justify-between"><Button variant="outline" onClick={() => setStep(0)}>Back</Button>
            <Button onClick={validate} disabled={busy || !Object.values(cmap).some(Boolean)}>{busy && <Spinner />} Validate all rows</Button></div>
        </div>
      )}

      {step === 2 && val && (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 md:grid-cols-5">
            {[["Rows", val.rows_total], ["Valid", val.valid], ["Duplicates", val.duplicates], ["Errors", val.errors], ["Warnings", val.warnings]].map(([k, v]) => (
              <Card key={k} className="p-4"><div className="text-xs text-text-3">{k}</div><div className="text-2xl font-semibold tabular">{fmt.int(v)}</div></Card>))}
          </div>
          {val.valid === 0 && <Alert tone="warning" title="Nothing to import">No valid new rows. Adjust the mapping or check the problems below.</Alert>}
          <Card><CardHeader><CardTitle>Problems ({val.problems.length}{val.problems.length >= 500 ? "+" : ""})</CardTitle>
            <p className="text-xs text-text-3">Errors and duplicates are skipped; warnings mean an optional value was dropped but the row is kept.</p></CardHeader>
            <CardContent>
              <Table dense empty="No problems found." rowKey={(r, i) => i} columns={[{ key: "row", label: "Row" }, { key: "field", label: "Field" },
                { key: "code", label: "Type", render: (r) => <Badge tone={r.code === "duplicate" ? "neutral" : r.code.includes("warning") ? "warning" : "danger"}>{r.code}</Badge> },
                { key: "message", label: "Problem" }]} rows={val.problems.slice((errPage - 1) * 20, errPage * 20)} />
              {val.problems.length > 20 && <Pagination page={errPage} pageSize={20} total={val.problems.length} onChange={setErrPage} />}
            </CardContent></Card>
          {val.mapped_preview?.length > 0 && <Card><CardHeader><CardTitle>Mapped preview</CardTitle></CardHeader>
            <CardContent><div className="max-h-64 overflow-auto"><Table dense rowKey={(r, i) => i} columns={Object.keys(val.mapped_preview[0]).filter((k) => k !== "description").map((k) => ({ key: k, label: k, render: (r) => <span className="text-xs">{Array.isArray(r[k]) ? r[k].join("; ") : String(r[k] ?? "")}</span> }))} rows={val.mapped_preview} /></div></CardContent></Card>}
          <Card className="flex flex-wrap items-end justify-between gap-3 p-4">
            <Field label="Save this mapping as a preset (optional)"><Input className="w-72" value={saveAs} onChange={(e) => setSaveAs(e.target.value)} placeholder="e.g. My job board export" /></Field>
            <div className="flex gap-2"><Button variant="outline" onClick={() => setStep(1)}>Back</Button>
              <Button onClick={commit} disabled={busy || val.valid === 0}>{busy && <Spinner />} Import {fmt.int(val.valid)} rows</Button></div>
          </Card>
        </div>
      )}

      {step === 3 && batch && (
        <Card className="space-y-4 p-6">
          <div className="flex items-center gap-2 font-medium"><CheckCircle2 className="h-5 w-5 text-good" /> Import #{batch.id} started</div>
          <TaskProgress taskId={batch.task_id} label="Import → NLP processing → trend snapshot" />
          <p className="text-sm text-text-3">This runs in the background worker — you can leave this page. Progress is also visible in the import history.</p>
          <div className="flex gap-2"><Button onClick={() => nav(`/import/${batch.id}`)}>View import details</Button>
            <Button variant="outline" onClick={() => { setStep(0); setPrev(null); setVal(null); setBatch(null); }}>Import another file</Button></div>
        </Card>
      )}
    </div>
  );
}
