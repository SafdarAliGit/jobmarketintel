import { useState } from "react";
import { Briefcase, Building2, DollarSign, Sparkles, Upload } from "lucide-react";
import { Link } from "react-router-dom";
import { useApi } from "@/api/hooks";
import { ChartCard, HBar, Lines, StackedArea } from "@/components/charts/charts";
import { EmptyState, ErrorBlock, FilterBar, LoadingBlock, PageHeader, Stat } from "@/components/layout/common";
import { Select } from "@/components/ui/form";
import { Alert, Badge, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export default function Dashboard() {
  const [f, setF] = useState({});
  const [gran, setGran] = useState("month");
  const [cat, setCat] = useState("");
  const ov = useApi("/analytics/overview", f);
  const byCat = useApi("/analytics/top-skills-by-category", { country: f.country, date_from: f.date_from, date_to: f.date_to });
  const trends = useApi("/analytics/trends", { ...f, granularity: gran });
  const catTrend = useApi("/analytics/category-trend", { country: f.country, date_from: f.date_from, date_to: f.date_to, granularity: gran });
  const emerging = useApi("/analytics/emerging", { category: f.category, country: f.country });

  if (ov.isLoading) return <LoadingBlock />;
  if (ov.error) return <ErrorBlock error={ov.error} />;
  const o = ov.data;
  const cats = byCat.data || [];
  const selCat = cats.find((c) => c.slug === (cat || f.category)) || cats.find((c) => c.total_jobs > 0) || cats[0];

  return (
    <div>
      <PageHeader title="Dashboard" description="All figures are computed from the job records stored in this installation." />
      <FilterBar value={f} onChange={setF} />
      {o.jobs === 0 ? (
        <EmptyState />
      ) : (
        <div className="space-y-4">
          {(o.nlp_pending > 0 || o.nlp_failed > 0) && (
            <Alert tone="warning" title="Some jobs are not fully processed">
              {fmt.int(o.nlp_pending)} pending and {fmt.int(o.nlp_failed)} failed NLP extractions — skill statistics exclude them until processing completes.
            </Alert>
          )}
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            <Stat label="Jobs" accent="indigo" icon={Briefcase} value={fmt.int(o.jobs)} sub={o.date_range[0] ? `${fmt.date(o.date_range[0])} – ${fmt.date(o.date_range[1])}` : null} />
            <Stat label="Companies" accent="sky" icon={Building2} value={fmt.int(o.companies)} />
            <Stat label="Distinct skills" accent="violet" icon={Sparkles} value={fmt.int(o.distinct_skills)} />
            <Stat label="With salary" accent="emerald" icon={DollarSign} value={fmt.int(o.with_salary)} sub={`${o.salary_coverage}% of jobs`} />
            <Stat label="Last import" accent="amber" icon={Upload} value={o.last_import ? fmt.int(o.last_import.rows) : "—"}
              sub={o.last_import ? <Link className="text-primary" to={`/import/${o.last_import.id}`}>{o.last_import.file}</Link> : "none"} />
          </div>
          <div className="grid gap-4 xl:grid-cols-2">
            <ChartCard title={`Top 10 skills — ${selCat?.category || "all"}`} n={selCat?.total_jobs}
              actions={<Select className="h-8 w-44 text-xs" value={selCat?.slug} onChange={setCat}
                options={cats.map((c) => ({ value: c.slug, label: `${c.category} (${c.total_jobs})` }))} />}
              table={selCat && { columns: [{ key: "rank", label: "#" }, { key: "skill", label: "Skill" }, { key: "jobs", label: "Jobs", align: "right" }, { key: "share", label: "Share %", align: "right" }], rows: selCat.items }}>
              {selCat && selCat.items.length ? <HBar items={selCat.items} /> : <EmptyState compact title="No jobs in this category" message="No imported job is classified into this category yet." />}
            </ChartCard>
            <ChartCard title="Skill demand trend" description="Share of jobs mentioning each top skill"
              n={trends.data?.totals?.reduce((a, b) => a + b, 0)}
              actions={<Select className="h-8 w-28 text-xs" value={gran} onChange={setGran} options={["week", "month", "quarter"]} />}
              table={trends.data && { columns: [{ key: "p", label: "Period" }, { key: "n", label: "Jobs", align: "right" }, ...Object.keys(trends.data.series).map((s) => ({ key: s, label: `${s} %`, align: "right" }))],
                rows: trends.data.periods.map((p, i) => ({ id: p, p, n: trends.data.totals[i], ...Object.fromEntries(Object.entries(trends.data.series).map(([k, v]) => [k, v.shares[i]])) })) }}>
              {trends.data?.periods?.length > 1 ? <Lines x={trends.data.periods} series={trends.data.series} /> :
                <EmptyState compact title="Not enough dated jobs" message="Trends need jobs posted in at least two periods." />}
              {trends.data?.undated_jobs > 0 && <p className="mt-1 text-xs text-text-3">{fmt.int(trends.data.undated_jobs)} jobs without a posting date are excluded from trends.</p>}
            </ChartCard>
            <ChartCard title="Jobs by category over time" table={catTrend.data && { columns: [{ key: "p", label: "Period" }, ...Object.keys(catTrend.data.series).map((s) => ({ key: s, label: s, align: "right" }))],
              rows: catTrend.data.periods.map((p, i) => ({ id: p, p, ...Object.fromEntries(Object.entries(catTrend.data.series).map(([k, v]) => [k, v[i]])) })) }}>
              {catTrend.data?.periods?.length > 1 ? <StackedArea x={catTrend.data.periods} series={catTrend.data.series}
                slugs={Object.fromEntries((o.by_category || []).map((c) => [c.category, c.slug]))} /> : <EmptyState compact title="Not enough dated jobs" message="" />}
            </ChartCard>
            <ChartCard title="Emerging technologies"
              description={emerging.data ? `Recent n = ${fmt.int(emerging.data.recent_n)} vs previous n = ${fmt.int(emerging.data.previous_n)} · min support ${emerging.data.thresholds?.min_support}` : ""}>
              <Table dense empty="No skill meets the emerging thresholds for this selection."
                columns={[{ key: "skill", label: "Skill" },
                  { key: "x", label: "Share then → now", render: (r) => <span className="tabular">{r.previous_share}% → {r.recent_share}%</span> },
                  { key: "delta_pp", label: "Δ pp", align: "right", render: (r) => <span className="text-good">+{r.delta_pp}</span> },
                  { key: "recent_jobs", label: "n", align: "right" },
                  { key: "new", label: "", render: (r) => r.new ? <Badge tone="primary">new</Badge> : null }]}
                rows={(emerging.data?.items || []).slice(0, 10)} rowKey={(r) => r.skill} />
            </ChartCard>
          </div>
          <ChartCard title="Jobs by category">
            <Table dense columns={[{ key: "category", label: "Category" }, { key: "jobs", label: "Jobs", align: "right", render: (r) => fmt.int(r.jobs) },
              { key: "share", label: "Share", align: "right", render: (r) => fmt.pct((100 * r.jobs) / o.jobs) }]} rows={o.by_category} rowKey={(r) => r.category} />
          </ChartCard>
        </div>
      )}
    </div>
  );
}
