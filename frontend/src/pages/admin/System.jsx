import { Download } from "lucide-react";
import { useState } from "react";
import { api, download } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Checkbox, Field, Input } from "@/components/ui/form";
import { Alert, Badge, Pagination, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export function Roles() {
  const { data } = useApi("/roles");
  const [sel, setSel] = useState(null);
  const [msg, setMsg] = useState(null);
  const save = useApiMutation(() => api("/roles", { method: "POST", body: sel }), { invalidate: ["/roles"], onSuccess: () => setMsg({ tone: "success", text: "Role saved." }), onError: (e) => setMsg({ tone: "error", text: e.message }) });
  if (!data) return null;
  const perms = Object.entries(data.permissions);
  return (
    <div className="grid gap-4 lg:grid-cols-3">
      <Card><Table onRowClick={(r) => { setMsg(null); setSel({ code: r.code, name: r.name, description: r.description, permissions: r.permissions }); }}
        columns={[{ key: "name", label: "Role" }, { key: "code", label: "Code" }, { key: "users", label: "Users", align: "right" }]} rows={data.roles} /></Card>
      {sel && <Card className="lg:col-span-2"><CardHeader><CardTitle>{sel.name} — permissions</CardTitle></CardHeader>
        <CardContent className="space-y-2">
          <div className="grid gap-2 sm:grid-cols-2">{perms.map(([k, label]) => (
            <Checkbox key={k} checked={sel.permissions.includes(k)} label={<span><span className="font-mono text-xs">{k}</span> <span className="text-text-3">— {label}</span></span>}
              onChange={(c) => setSel({ ...sel, permissions: c ? [...sel.permissions, k] : sel.permissions.filter((x) => x !== k) })} />))}</div>
          <div className="flex items-center gap-3 pt-2"><Button onClick={() => save.mutate()} disabled={sel.code === "admin"}>Save role</Button>
            {sel.code === "admin" && <span className="text-xs text-text-3">The administrator role always has every permission.</span>}
            {msg && <Alert tone={msg.tone}>{msg.text}</Alert>}</div>
        </CardContent></Card>}
    </div>
  );
}

export function Organizations() {
  const { data } = useApi("/organizations");
  const [name, setName] = useState("");
  const add = useApiMutation(() => api("/organizations", { method: "POST", body: { name, kind: "university" } }), { invalidate: ["/organizations"], onSuccess: () => setName("") });
  return (
    <Card><div className="flex gap-2 p-4"><Input className="w-72" placeholder="New organization (e.g. university name)" value={name} onChange={(e) => setName(e.target.value)} />
      <Button onClick={() => name.trim() && add.mutate()}>Add</Button></div>
      <Table columns={[{ key: "name", label: "Name" }, { key: "kind", label: "Kind" }, { key: "members", label: "Members", align: "right" }]} rows={data || []} /></Card>
  );
}

export function AuditLog() {
  const [f, setF] = useState({ action: "", actor: "" });
  const [page, setPage] = useState(1);
  const [open, setOpen] = useState(null);
  const { data } = useApi("/audit", { ...f, page, page_size: 50 });
  return (
    <Card>
      <div className="flex gap-2 p-4"><Input className="w-56" placeholder="Action contains…" value={f.action} onChange={(e) => setF({ ...f, action: e.target.value })} />
        <Input className="w-48" placeholder="Actor…" value={f.actor} onChange={(e) => setF({ ...f, actor: e.target.value })} /></div>
      <Table dense onRowClick={(r) => setOpen(open === r.id ? null : r.id)} columns={[{ key: "ts", label: "Time", render: (r) => fmt.datetime(r.ts) }, { key: "actor", label: "Actor" },
        { key: "action", label: "Action", render: (r) => <code className="text-xs">{r.action}</code> }, { key: "obj", label: "Object", render: (r) => `${r.object_type}${r.object_id ? `:${r.object_id}` : ""}` },
        { key: "ip", label: "IP" }, { key: "changes", label: "Changes", render: (r) => <pre className={open === r.id ? "max-w-xl whitespace-pre-wrap text-xs" : "max-w-xs truncate text-xs text-text-3"}>{JSON.stringify(r.changes, null, open === r.id ? 2 : 0)}</pre> }]}
        rows={data?.items || []} />
      <div className="px-3"><Pagination page={page} pageSize={50} total={data?.total} onChange={setPage} /></div>
    </Card>
  );
}

export function System() {
  const st = useApi("/system/status", null, { refetchInterval: 5000 });
  const tasks = useApi("/tasks", { page_size: 20 }, { refetchInterval: 3000 });
  const backups = useApi("/backups");
  const [msg, setMsg] = useState(null);
  const mk = useApiMutation(() => api("/backups", { method: "POST" }), { invalidate: ["/backups"], onSuccess: (r) => setMsg({ tone: "success", text: `Backup created: ${r.name}` }), onError: (e) => setMsg({ tone: "error", text: e.message }) });
  const cancel = useApiMutation((id) => api(`/tasks/${id}/cancel`, { method: "POST" }), { invalidate: ["/tasks"] });
  const retry = useApiMutation((id) => api(`/tasks/${id}/retry`, { method: "POST" }), { invalidate: ["/tasks"] });
  const s = st.data;
  return (
    <div className="space-y-4">
      {s && <div className="grid gap-4 lg:grid-cols-3">
        <Card><CardHeader><CardTitle>Application</CardTitle></CardHeader><CardContent className="space-y-1 text-sm">
          <div>Version {s.version} · Python {s.python}</div><div className="text-xs text-text-3">{s.platform}</div>
          <div>Database: {s.database.engine}{s.database.size != null ? ` · ${fmt.bytes(s.database.size)}` : ""}</div>
          <div>Web process memory: {s.memory_mb} MB</div></CardContent></Card>
        <Card><CardHeader><CardTitle>Services</CardTitle></CardHeader><CardContent className="space-y-1 text-sm">
          <div>NLP engine: {s.nlp.ok ? <Badge tone="good">running</Badge> : <Badge tone="danger">offline</Badge>} <span className="text-xs text-text-3">{s.nlp.mode}{s.nlp.spacy_model ? ` · ${s.nlp.spacy_model}` : ""}</span></div>
          {s.workers.length === 0 && <div>Workers: <Badge tone="danger">none running</Badge></div>}
          {s.workers.map((w) => <div key={w.name}>{w.name}: {w.alive ? <Badge tone="good">alive</Badge> : <Badge tone="warning">stale</Badge>} <span className="text-xs text-text-3">pid {w.pid}</span></div>)}
          <div className="text-xs text-text-3">Start/stop services from the desktop Control Board.</div></CardContent></Card>
        <Card><CardHeader><CardTitle>Task queue</CardTitle></CardHeader><CardContent className="space-y-1 text-sm">
          {Object.entries(s.queue).map(([k, v]) => <div key={k} className="flex justify-between"><span>{k}</span><span className="tabular">{v}</span></div>)}</CardContent></Card>
      </div>}
      <Card><CardHeader><CardTitle>Background tasks</CardTitle></CardHeader>
        <Table dense columns={[{ key: "id", label: "#" }, { key: "kind", label: "Kind" },
          { key: "status", label: "Status", render: (t) => <Badge tone={t.status === "done" ? "good" : t.status === "failed" ? "danger" : "warning"}>{t.status}</Badge> },
          { key: "progress", label: "Progress", render: (t) => `${t.progress}% ${t.message ? `· ${t.message}` : ""}` },
          { key: "created_at", label: "Created", render: (t) => fmt.datetime(t.created_at) },
          { key: "error", label: "Error", render: (t) => <span className="text-xs text-danger" title={t.error}>{t.error?.split("\n")[0]?.slice(0, 80)}</span> },
          { key: "a", label: "", render: (t) => <div className="flex gap-1">{["queued", "running"].includes(t.status) && <Button size="sm" variant="ghost" onClick={() => cancel.mutate(t.id)}>Cancel</Button>}
            {["failed", "cancelled"].includes(t.status) && <Button size="sm" variant="ghost" onClick={() => retry.mutate(t.id)}>Retry</Button>}</div> }]}
          rows={tasks.data?.items || []} empty="No tasks." /></Card>
      <Card><CardHeader><CardTitle>Database backups</CardTitle>
        <p className="text-xs text-text-3">Backups are verified (checksum + integrity check). Restoring requires stopping services — use the desktop Control Board → Backup.</p></CardHeader>
        <CardContent className="space-y-3"><div className="flex items-center gap-3"><Button onClick={() => mk.mutate()} disabled={mk.isPending}>Create backup now</Button>{msg && <Alert tone={msg.tone}>{msg.text}</Alert>}</div>
          <Table dense rowKey={(b) => b.name} columns={[{ key: "name", label: "File" }, { key: "size", label: "Size", align: "right", render: (b) => fmt.bytes(b.size) },
            { key: "v", label: "App version", render: (b) => b.manifest?.app_version }, { key: "jobs", label: "Jobs", align: "right", render: (b) => fmt.int(b.manifest?.counts?.jobs_job) },
            { key: "a", label: "", render: (b) => <Button size="sm" variant="ghost" onClick={() => download(`/backups/${b.name}/download`, b.name)}><Download className="h-3.5 w-3.5" /></Button> }]}
            rows={backups.data || []} empty="No backups yet." /></CardContent></Card>
    </div>
  );
}
