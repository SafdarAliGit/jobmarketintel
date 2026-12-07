import { Search } from "lucide-react";
import { useState } from "react";
import { useNavigate, useSearchParams } from "react-router-dom";
import { useApi } from "@/api/hooks";
import { EmptyState, ErrorBlock, LoadingBlock, PageHeader } from "@/components/layout/common";
import { Button } from "@/components/ui/button";
import { Card } from "@/components/ui/card";
import { Checkbox, Input, Select } from "@/components/ui/form";
import { Badge, Pagination, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export default function Jobs() {
  const [sp] = useSearchParams();
  const nav = useNavigate();
  const [f, setF] = useState({ q: sp.get("q") || "", skill: sp.get("skill") || "", category: sp.get("category") || "",
    import_batch: sp.get("import_batch") || "", nlp_status: sp.get("nlp_status") || "" });
  const [q, setQ] = useState(f.q);
  const [page, setPage] = useState(1);
  const meta = useApi("/meta/filters");
  const { data, isLoading, error } = useApi("/jobs", { ...f, page, page_size: 25 }, { placeholderData: (p) => p });
  const set = (k) => (v) => { setF({ ...f, [k]: v }); setPage(1); };
  const m = meta.data || {};
  return (
    <div>
      <PageHeader title="Jobs" description="Search and filter imported job postings." />
      <Card className="mb-4 space-y-3 p-3">
        <form className="flex gap-2" onSubmit={(e) => { e.preventDefault(); set("q")(q); }}>
          <div className="relative flex-1">
            <Search className="absolute left-2.5 top-2.5 h-4 w-4 text-text-3" aria-hidden />
            <Input className="pl-8" placeholder="Full-text search in titles, descriptions and companies…" value={q} onChange={(e) => setQ(e.target.value)} aria-label="Search jobs" />
          </div>
          <Button type="submit">Search</Button>
        </form>
        <div className="grid grid-cols-2 gap-2 md:grid-cols-4 xl:grid-cols-8">
          <Select value={f.category} onChange={set("category")} placeholder="Any category" options={(m.categories || []).map((c) => ({ value: c.slug, label: c.name }))} />
          <Select value={f.country} onChange={set("country")} placeholder="Any country" options={(m.countries || []).map((c) => ({ value: c.code, label: c.code }))} />
          <Select value={f.seniority} onChange={set("seniority")} placeholder="Any seniority" options={m.seniority || []} />
          <Select value={f.remote_type} onChange={set("remote_type")} placeholder="Any work mode" options={m.remote_types || []} />
          <Select value={f.employment_type} onChange={set("employment_type")} placeholder="Any contract" options={m.employment_types || []} />
          <Input placeholder="Skill (exact)" value={f.skill} onChange={(e) => set("skill")(e.target.value)} />
          <Input type="number" min="0" placeholder="Min yrs exp" value={f.exp_min || ""} onChange={(e) => set("exp_min")(e.target.value)} />
          <Select value={f.sort} onChange={set("sort")} placeholder="Newest first" options={[{ value: "posted", label: "Oldest first" }, { value: "title", label: "Title A–Z" }, { value: "company", label: "Company A–Z" }]} />
        </div>
        <div className="flex flex-wrap items-center gap-4">
          <Checkbox checked={f.has_salary} onChange={set("has_salary")} label="Has salary" />
          <Checkbox checked={f.uncategorized} onChange={set("uncategorized")} label="Uncategorized only" />
          <div className="flex items-center gap-2 text-sm"><span className="text-text-3">Posted</span>
            <input type="date" className="h-8 rounded border border-border bg-surface px-2 text-sm" value={f.date_from || ""} onChange={(e) => set("date_from")(e.target.value)} aria-label="Posted from" />
            <span className="text-text-3">to</span>
            <input type="date" className="h-8 rounded border border-border bg-surface px-2 text-sm" value={f.date_to || ""} onChange={(e) => set("date_to")(e.target.value)} aria-label="Posted to" />
          </div>
          {f.import_batch && <Badge tone="primary">Import #{f.import_batch} <button onClick={() => set("import_batch")("")} aria-label="Remove import filter">×</button></Badge>}
        </div>
      </Card>
      <Card>
        {isLoading ? <div className="p-4"><LoadingBlock /></div> : error ? <ErrorBlock error={error} /> :
          data.total === 0 && !Object.values(f).some(Boolean) ? <EmptyState /> : (
            <>
              <Table onRowClick={(r) => nav(`/jobs/${r.id}`)} empty="No jobs match these filters."
                columns={[
                  { key: "title", label: "Title", render: (r) => <span className="font-medium">{r.title}</span> },
                  { key: "company", label: "Company" },
                  { key: "location", label: "Location", className: "hidden md:table-cell" },
                  { key: "category", label: "Category", render: (r) => r.category || <span className="text-text-3">—</span> },
                  { key: "skills", label: "Skills", className: "hidden lg:table-cell", render: (r) => <span className="text-xs text-text-2">{r.skills.slice(0, 5).join(", ")}{r.skills.length > 5 ? "…" : ""}</span> },
                  { key: "posted_at", label: "Posted", render: (r) => fmt.date(r.posted_at) },
                  { key: "nlp_status", label: "", render: (r) => r.nlp_status !== "done" ? <Badge tone={r.nlp_status === "failed" ? "danger" : "warning"}>{r.nlp_status}</Badge> : null },
                ]} rows={data.items} />
              <div className="px-3"><Pagination page={page} pageSize={25} total={data.total} onChange={setPage} /></div>
            </>
          )}
      </Card>
      <p className="mt-2 text-xs text-text-3">Export the full filtered list as CSV from <a className="text-primary" href="/reports">Reports → Job export</a>.</p>
    </div>
  );
}
