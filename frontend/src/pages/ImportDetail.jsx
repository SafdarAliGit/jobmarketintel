import { ArrowLeft, CheckCircle2, Copy, Download, FileSpreadsheet, Trash2, XCircle } from "lucide-react";
import { Link, useNavigate, useParams } from "react-router-dom";
import { api, download } from "@/api/client";
import { useApi, useApiMutation } from "@/api/hooks";
import { ErrorBlock, LoadingBlock, PageHeader, Stat } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card, CardContent, CardHeader, CardTitle } from "@/components/ui/card";
import { Alert, Badge, Progress, Table } from "@/components/ui/misc";
import { useAuth } from "@/auth/AuthContext";
import { fmt } from "@/lib/utils";

export default function ImportDetail() {
  const { id } = useParams();
  const nav = useNavigate();
  const { can } = useAuth();
  const { data: b, isLoading, error } = useApi(`/imports/${id}`, null, {
    refetchInterval: (q) => (["done", "failed", "cancelled"].includes(q.state.data?.status) ? false : 2000) });
  const del = useApiMutation(() => api(`/imports/${id}`, { method: "DELETE" }), { invalidate: ["/imports", "/analytics", "/jobs"], onSuccess: () => nav("/import") });
  if (isLoading) return <LoadingBlock />;
  if (error) return <ErrorBlock error={error} />;
  const running = !["done", "failed", "cancelled"].includes(b.status);
  return (
    <div className="space-y-4">
      <Link to="/import" className="inline-flex items-center gap-1 text-sm text-text-3 hover:text-text"><ArrowLeft className="h-4 w-4" /> Import</Link>
      <PageHeader title={`Import #${b.id}: ${b.file}`} description={`${b.kind.toUpperCase()} · ${fmt.bytes(b.size)} · uploaded by ${b.uploaded_by} on ${fmt.datetime(b.created_at)}${b.mapping ? ` · preset “${b.mapping}”` : ""}`}
        actions={<>
          <Link to={`/jobs?import_batch=${b.id}`}><Button variant="outline">View jobs</Button></Link>
          {b.error_count > 0 && <Button variant="outline" onClick={() => download(`/imports/${b.id}/errors.csv`, `import-${b.id}-errors.csv`)}><Download className="h-4 w-4" /> Error report</Button>}
          {can("edit_jobs") && b.status === "done" && <Button variant="destructive" onClick={() => confirm(`Delete all ${b.rows_imported} jobs created by this import?`) && del.mutate()}><Trash2 className="h-4 w-4" /> Delete imported jobs</Button>}
        </>} />
      <div className="flex items-center gap-2"><span className="text-sm text-text-3">Status</span>
        <Badge tone={b.status === "done" ? "good" : b.status === "failed" ? "danger" : "warning"}>{b.status}</Badge></div>
      {running && b.task && <div className="space-y-1"><div className="text-xs text-text-3">{b.task.message}</div><Progress value={b.task.progress} /></div>}
      {b.message && <Alert tone={b.status === "failed" ? "error" : "info"}>{b.message}</Alert>}
      {b.task?.error && b.status === "failed" && <Alert tone="error">{b.task.error.split("\n")[0]}</Alert>}
      <div className="grid grid-cols-2 gap-3 md:grid-cols-4">
        <Stat label="Rows in file" accent="sky" icon={FileSpreadsheet} value={fmt.int(b.rows_total)} /><Stat label="Imported" accent="emerald" icon={CheckCircle2} value={fmt.int(b.rows_imported)} />
        <Stat label="Duplicates skipped" accent="amber" icon={Copy} value={fmt.int(b.rows_duplicate)} /><Stat label="Rejected (errors)" accent="rose" icon={XCircle} value={fmt.int(b.rows_error)} />
      </div>
      <Card><CardHeader><CardTitle>Row problems ({fmt.int(b.error_count)})</CardTitle></CardHeader>
        <CardContent><Table dense rowKey={(r, i) => i} empty="No problems." columns={[{ key: "row", label: "Row" }, { key: "field", label: "Field" },
          { key: "code", label: "Type", render: (r) => <Badge tone={r.code === "duplicate" ? "neutral" : r.code.includes("warning") ? "warning" : "danger"}>{r.code}</Badge> },
          { key: "message", label: "Message" }]} rows={b.errors} /></CardContent></Card>
      <Card><CardHeader><CardTitle>Mapping used</CardTitle></CardHeader>
        <CardContent><pre className="overflow-auto rounded bg-surface-2 p-3 text-xs">{JSON.stringify(b.mapping_snapshot, null, 2)}</pre></CardContent></Card>
    </div>
  );
}
