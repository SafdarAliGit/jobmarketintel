import { useState } from "react";
import { useNavigate } from "react-router-dom";
import { useApi } from "@/api/hooks";
import { ChartCard, Heatmap, HBar, Lines } from "@/components/charts/charts";
import { EmptyState, FilterBar, LoadingBlock, PageHeader } from "@/components/layout/common";
import { Checkbox, Input, Select } from "@/components/ui/form";
import { Badge, Table } from "@/components/ui/misc";
import { Card } from "@/components/ui/card";
import { fmt } from "@/lib/utils";

export default function SkillsTrends() {
  const nav = useNavigate();
  const [f, setF] = useState({});
  const [soft, setSoft] = useState(false);
  const [kind, setKind] = useState("");
  const [picked, setPicked] = useState("");
  const [gran, setGran] = useState("month");
  const p = { ...f, include_soft: soft };
  const top = useApi("/analytics/top-skills", { ...p, n: 20 });
  const freq = useApi("/analytics/skill-frequency", { ...p, kind });
  const trends = useApi("/analytics/trends", { ...p, granularity: gran, skills: picked, top: 6 });
  const corr = useApi("/analytics/correlation", { ...f, n: 15 });
  if (top.isLoading) return <LoadingBlock />;
  const total = top.data?.total_jobs || 0;
  return (
    <div>
      <PageHeader title="Skills & Trends" description="Skill demand, frequency, co-occurrence and historical trends." />
      <FilterBar value={f} onChange={setF} extra={<div className="pb-2"><Checkbox checked={soft} onChange={setSoft} label="Include soft skills" /></div>} />
      {total === 0 ? <EmptyState /> : (
        <div className="grid gap-4 xl:grid-cols-2">
          <ChartCard title="Top 20 demanded skills" n={total}
            table={{ columns: [{ key: "rank", label: "#" }, { key: "skill", label: "Skill" }, { key: "kind", label: "Kind" }, { key: "jobs", label: "Jobs", align: "right" }, { key: "share", label: "Share %", align: "right" }], rows: top.data.items }}>
            <HBar items={top.data.items} />
          </ChartCard>
          <ChartCard title="Historical trend" description="Share of jobs per period"
            actions={<>
              <Input className="h-8 w-56 text-xs" placeholder="Skills, comma separated (blank = top 6)" value={picked} onChange={(e) => setPicked(e.target.value)} aria-label="Skills to compare" />
              <Select className="h-8 w-24 text-xs" value={gran} onChange={setGran} options={["week", "month", "quarter"]} /></>}
            table={trends.data && { columns: [{ key: "p", label: "Period" }, { key: "n", label: "Jobs", align: "right" }, ...Object.keys(trends.data.series).map((s) => ({ key: s, label: `${s} %`, align: "right" }))],
              rows: trends.data.periods.map((pp, i) => ({ id: pp, p: pp, n: trends.data.totals[i], ...Object.fromEntries(Object.entries(trends.data.series).map(([k, v]) => [k, v.shares[i]])) })) }}>
            {trends.data?.periods?.length > 1 ? <Lines x={trends.data.periods} series={trends.data.series} height={380} /> : <EmptyState compact title="Not enough dated jobs" message="" />}
          </ChartCard>
          <ChartCard title="Skill co-occurrence" description="Jaccard similarity between the top 15 skills (share of jobs requiring both among jobs requiring either)" n={corr.data?.total_jobs}
            table={corr.data && { columns: [{ key: "a", label: "Skill" }, ...corr.data.skills.map((s) => ({ key: s, label: s, align: "right" }))],
              rows: corr.data.skills.map((s, i) => ({ id: s, a: s, ...Object.fromEntries(corr.data.skills.map((t, j) => [t, corr.data.counts[i][j]])) })) }}>
            {corr.data?.skills?.length > 1 ? <Heatmap x={corr.data.skills} y={corr.data.skills} z={corr.data.jaccard} height={460} zTitle="Jaccard" /> : <EmptyState compact title="Not enough data" message="" />}
          </ChartCard>
          <Card className="p-0">
            <div className="flex items-center justify-between p-4 pb-2">
              <div><div className="text-sm font-semibold">Skill frequency</div><div className="text-xs text-text-3">n = {fmt.int(freq.data?.total_jobs)} jobs · click a skill to see its jobs</div></div>
              <Select className="h-8 w-36 text-xs" value={kind} onChange={setKind} placeholder="All kinds"
                options={["language", "framework", "library", "platform", "tool", "database", "concept", "methodology", "soft"]} />
            </div>
            <div className="max-h-[460px] overflow-y-auto">
              <Table dense onRowClick={(r) => nav(`/jobs?skill=${encodeURIComponent(r.skill)}`)}
                columns={[{ key: "skill", label: "Skill" }, { key: "kind", label: "Kind", render: (r) => <Badge>{r.kind}</Badge> },
                  { key: "jobs", label: "Jobs", align: "right", render: (r) => fmt.int(r.jobs) }, { key: "share", label: "Share", align: "right", render: (r) => fmt.pct(r.share) },
                  { key: "required_jobs", label: "Marked required", align: "right", render: (r) => fmt.int(r.required_jobs) }]}
                rows={freq.data?.items || []} />
            </div>
          </Card>
        </div>
      )}
    </div>
  );
}
