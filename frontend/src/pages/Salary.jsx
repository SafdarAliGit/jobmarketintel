import { useState } from "react";
import { useApi } from "@/api/hooks";
import { BoxByGroup, ChartCard, Scatter, VBar } from "@/components/charts/charts";
import { EmptyState, FilterBar, LoadingBlock, PageHeader } from "@/components/layout/common";
import { Select } from "@/components/ui/form";
import { Alert, Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export default function Salary() {
  const [f, setF] = useState({});
  const [cur, setCur] = useState("");
  const sal = useApi("/analytics/salary", { ...f, currency: cur });
  const exp = useApi("/analytics/experience", f);
  const cats = useApi("/meta/filters");
  if (sal.isLoading) return <LoadingBlock />;
  const s = sal.data;
  const slugs = Object.fromEntries((cats.data?.categories || []).map((c) => [c.name, c.slug]));
  const curOptions = [...new Set([...Object.keys(s.currencies || {}), ...(s.rates_available.length ? [s.base_currency] : [])])].filter((c) => c !== "?");
  return (
    <div>
      <PageHeader title="Salary & Experience" description="Annualised advertised salaries and experience requirements." />
      <FilterBar value={f} onChange={setF} show={["category", "country", "seniority", "date"]}
        extra={<div><label className="mb-1 block text-xs text-text-3">Currency</label>
          <Select className="w-32" value={cur || s.currency} onChange={setCur} options={curOptions} /></div>} />
      {s.total_jobs === 0 ? <EmptyState /> : (
        <div className="space-y-4">
          <Alert tone="info">
            {fmt.int(s.jobs_with_salary)} of {fmt.int(s.total_jobs)} jobs state a salary ({fmt.pct((100 * s.jobs_with_salary) / s.total_jobs)}); {fmt.int(s.points_in_currency)} are in or convertible to {s.currency}.
            {!s.rates_available.length && " Other currencies are not converted until exchange rates are entered in Settings → Currency."}
          </Alert>
          <div className="grid gap-4 xl:grid-cols-2">
            <ChartCard title={`Salary distribution by category (${s.currency}, annual)`} n={s.points_in_currency}
              table={{ columns: [{ key: "k", label: "Category" }, { key: "n", label: "n", align: "right" }, { key: "q1", label: "Q1", align: "right" }, { key: "median", label: "Median", align: "right" }, { key: "q3", label: "Q3", align: "right" }],
                rows: Object.entries(s.by_category).map(([k, v]) => ({ id: k, k, ...v })) }}>
              {s.points_in_currency ? <BoxByGroup groups={s.values} slugs={slugs} currency={s.currency} /> : <EmptyState compact title="No salaries in this currency" message="" />}
            </ChartCard>
            <ChartCard title="Salary vs. required experience" n={s.scatter.length}>
              {s.scatter.length ? <Scatter points={s.scatter} currency={s.currency} /> : <EmptyState compact title="No jobs with both salary and experience" message="" />}
            </ChartCard>
            <ChartCard title="Median salary by seniority">
              <Table dense rowKey={(r) => r.k} columns={[{ key: "k", label: "Seniority" }, { key: "n", label: "n", align: "right" },
                { key: "median", label: `Median (${s.currency})`, align: "right", render: (r) => fmt.money(r.median, s.currency) },
                { key: "q", label: "Interquartile range", align: "right", render: (r) => `${fmt.money(r.q1, s.currency)} – ${fmt.money(r.q3, s.currency)}` }]}
                rows={Object.entries(s.by_seniority).map(([k, v]) => ({ k, ...v }))} />
            </ChartCard>
            <ChartCard title="Minimum experience required" n={exp.data?.with_experience}
              description={exp.data?.median != null ? `median ${exp.data.median} years` : ""}
              table={exp.data && { columns: [{ key: "k", label: "Years" }, { key: "v", label: "Jobs", align: "right" }], rows: Object.entries(exp.data.buckets).map(([k, v]) => ({ id: k, k, v })) }}>
              {exp.data?.with_experience ? <VBar labels={Object.keys(exp.data.buckets)} values={Object.values(exp.data.buckets)} /> : <EmptyState compact title="No experience requirements extracted" message="" />}
            </ChartCard>
          </div>
        </div>
      )}
    </div>
  );
}
