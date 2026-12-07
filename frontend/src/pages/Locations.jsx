import { Building, Home, Laptop, MapPinOff, CircleHelp } from "lucide-react";
import { useState } from "react";
import { useApi } from "@/api/hooks";
import { ChartCard, Choropleth, Heatmap } from "@/components/charts/charts";
import { EmptyState, FilterBar, LoadingBlock, PageHeader, Stat } from "@/components/layout/common";
import { Table } from "@/components/ui/misc";
import { fmt } from "@/lib/utils";

export default function Locations() {
  const [f, setF] = useState({});
  const { data, isLoading } = useApi("/analytics/locations", f);
  if (isLoading) return <LoadingBlock />;
  const r = data.remote || {};
  const tot = data.total_jobs || 1;
  return (
    <div>
      <PageHeader title="Locations" description="Where demand is, and which skills dominate each market." />
      <FilterBar value={f} onChange={setF} show={["category", "date"]} />
      {data.total_jobs === 0 ? <EmptyState /> : (
        <div className="space-y-4">
          <div className="grid grid-cols-2 gap-3 lg:grid-cols-5">
            {[["remote", "teal", Laptop], ["hybrid", "violet", Home], ["onsite", "sky", Building], ["unknown", "slate", CircleHelp]].map(([k, ac, ic]) => <Stat key={k} accent={ac} icon={ic} label={k[0].toUpperCase() + k.slice(1)} value={fmt.pct((100 * (r[k] || 0)) / tot)} sub={`${fmt.int(r[k] || 0)} jobs`} />)}
            <Stat label="Unknown location" accent="amber" icon={MapPinOff} value={fmt.int(data.unknown_location)} sub="no country identified" />
          </div>
          <ChartCard title="Jobs by country" n={data.total_jobs - data.unknown_location}
            table={{ columns: [{ key: "name", label: "Country" }, { key: "code", label: "Code" }, { key: "jobs", label: "Jobs", align: "right" }], rows: data.countries.map((c) => ({ ...c, id: c.code })) }}>
            {data.countries.length ? <Choropleth countries={data.countries} /> : <EmptyState compact title="No countries identified" message="" />}
          </ChartCard>
          <div className="grid gap-4 xl:grid-cols-2">
            <ChartCard title="Top cities">
              <Table dense rowKey={(c) => c.city + c.country} columns={[{ key: "city", label: "City" }, { key: "country", label: "Country" },
                { key: "jobs", label: "Jobs", align: "right" }, { key: "top_skill", label: "Top skill" }]} rows={data.cities} />
            </ChartCard>
            <ChartCard title="Skill demand by country" description="Share of each country's jobs requiring the skill (%)"
              table={{ columns: [{ key: "s", label: "Skill" }, ...data.heatmap.countries.map((c) => ({ key: c, label: c, align: "right" }))],
                rows: data.heatmap.skills.map((s, i) => ({ id: s, s, ...Object.fromEntries(data.heatmap.countries.map((c, j) => [c, data.heatmap.share[i][j]])) })) }}>
              {data.heatmap.skills.length ? <Heatmap x={data.heatmap.countries} y={data.heatmap.skills} z={data.heatmap.share} suffix="%" /> : <EmptyState compact title="Not enough data" message="" />}
            </ChartCard>
          </div>
        </div>
      )}
    </div>
  );
}
