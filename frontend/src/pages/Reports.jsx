import { Download, Trash2 } from "lucide-react";
import { useState } from "react";
import { api, download } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { useAuth } from "@/auth/AuthContext";
import { FilterBar, PageHeader } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Field, Select } from "@/components/ui/form";
import { Alert, Badge, Pagination, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

const TYPES = [
  { value: "top_skills", label: "Top demanded skills (per target category)" },
  { value: "trends", label: "Skill demand trends" },
  { value: "emerging", label: "Emerging technologies" },
  { value: "salary", label: "Salary analysis" },
  { value: "location", label: "Location analytics" },
  { value: "skill_gap", label: "My skill gap" },
  { value: "jobs", label: "Job export (filtered)" },
];

export default function Reports() {
  const { can } = useAuth();
  const [type, setType] = useState(can("view_analytics") ? "top_skills" : "skill_gap");
  const [kind, setKind] = useState("pdf");
  const [f, setF] = useState({});
  const [page, setPage] = useState(1);
  const [msg, setMsg] = useState(null);
  const list = useApi("/reports", { page }, { refetchInterval: (q) => (q.state.data?.items?.some((r) => r.status === "queued") ? 2000 : false) });
  const create = useApiMutation(() => api("/reports", { method: "POST", body: { report_type: type, kind, filters: f } }),
    { invalidate: ["/reports"], onSuccess: () => setMsg(null), onError: (e) => setMsg(e.message) });
  const del = useApiMutation((id) => api(`/reports/${id}`, { method: "DELETE" }), { invalidate: ["/reports"] });
  const types = can("view_analytics") ? TYPES : TYPES.filter((t) => t.value === "skill_gap");
  return (
    <div>
      <PageHeader title="Reports" description="Generate PDF and CSV reports from the stored data. Generated offline." />
      <Card className="mb-4"><CardHeader><CardTitle>New report</CardTitle></CardHeader>
        <CardContent className="space-y-3">
          <div className="flex flex-wrap items-end gap-3">
            <Field label="Report"><Select className="w-80" value={type} onChange={setType} options={types} /></Field>
            <Field label="Format"><Select className="w-28" value={kind} onChange={setKind} options={[{ value: "pdf", label: "PDF" }, { value: "csv", label: "CSV" }]} /></Field>
            <Button onClick={() => create.mutate()} disabled={create.isPending}>Generate</Button>
          </div>
          {type !== "skill_gap" && <FilterBar value={f} onChange={setF} show={["category", "country", "seniority", "date"]} />}
          {msg && <Alert tone="error">{msg}</Alert>}
        </CardContent></Card>
      <Card><Table columns={[
        { key: "created_at", label: "Generated", render: (r) => fmt.datetime(r.created_at) },
        { key: "report_type", label: "Type", render: (r) => TYPES.find((t) => t.value === r.report_type)?.label || r.report_type },
        { key: "params", label: "Filters", render: (r) => <span className="text-xs text-text-3">{Object.entries(r.params.filters || {}).map(([k, v]) => `${k}=${v}`).join(", ") || "none"}</span> },
        { key: "created_by", label: "By" },
        { key: "status", label: "Status", render: (r) => <Badge tone={r.status === "done" ? "good" : r.status === "failed" ? "danger" : "warning"} title={r.error}>{r.status}</Badge> },
        { key: "a", label: "", render: (r) => <div className="flex justify-end gap-1">
          {r.has_file && <Button size="sm" variant="outline" onClick={() => download(`/reports/${r.id}/download`, `jmi-${r.report_type}-${r.id}.${r.kind}`)}><Download className="h-3.5 w-3.5" /> {r.kind.toUpperCase()}</Button>}
          <Button size="sm" variant="ghost" onClick={() => del.mutate(r.id)} aria-label="Delete report"><Trash2 className="h-3.5 w-3.5" /></Button></div> },
      ]} rows={list.data?.items || []} empty="No reports yet." />
        <div className="px-3"><Pagination page={page} pageSize={25} total={list.data?.total} onChange={setPage} /></div></Card>
    </div>
  );
}
