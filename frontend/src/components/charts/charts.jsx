import { Table2, BarChart3 } from "lucide-react";
import { useState } from "react";
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card";
import { Table } from "@/components/ui/misc";
import { CATEGORY_SLOTS, fmt } from "@/lib/utils";
import Plot, { seqScale } from "./Plot";

/** Card with chart/table toggle — every chart has an accessible table view. */
export function ChartCard({ title, description, n, table, children, actions, className }) {
  const [view, setView] = useState("chart");
  return (
    <Card className={className}>
      <CardHeader className="flex-row items-start justify-between gap-2">
        <div>
          <CardTitle>{title}</CardTitle>
          {(description || n != null) && (
            <CardDescription>
              {description}{description && n != null ? " · " : ""}{n != null ? `n = ${fmt.int(n)} jobs` : ""}
            </CardDescription>
          )}
        </div>
        <div className="flex items-center gap-1">
          {actions}
          {table && (
            <button className="rounded p-1.5 text-text-3 hover:bg-surface-2" title={view === "chart" ? "Show table" : "Show chart"}
              aria-label={view === "chart" ? "Show table" : "Show chart"} onClick={() => setView(view === "chart" ? "table" : "chart")}>
              {view === "chart" ? <Table2 className="h-4 w-4" /> : <BarChart3 className="h-4 w-4" />}
            </button>
          )}
        </div>
      </CardHeader>
      <CardContent>{view === "table" && table ? <Table dense columns={table.columns} rows={table.rows} /> : children}</CardContent>
    </Card>
  );
}

/** Assign each entity a fixed slot by its first appearance in a stable key list (never by rank). */
export function slotColor(t, key, keys) {
  if (CATEGORY_SLOTS[key]) return t.series[CATEGORY_SLOTS[key] - 1];
  const i = keys.indexOf(key);
  return t.series[(i >= 0 ? i : 0) % 8];
}

export function HBar({ items, valueKey = "share", labelKey = "skill", suffix = "%", height, hover }) {
  const data = (t) => [{
    type: "bar", orientation: "h",
    y: items.map((i) => i[labelKey]).reverse(), x: items.map((i) => i[valueKey]).reverse(),
    marker: { color: t.series[0], cornerradius: 4 },
    text: items.map((i) => `${i[valueKey]}${suffix}`).reverse(), textposition: "outside", cliponaxis: false,
    textfont: { color: t.text2, size: 11 },
    customdata: items.map((i) => [i.jobs ?? i.value]).reverse(),
    hovertemplate: hover || `%{y}: %{x}${suffix}<br>%{customdata[0]} jobs<extra></extra>`,
  }];
  return <Plot ariaLabel="Bar chart" data={data} height={height || Math.max(220, items.length * 28 + 40)}
    layout={{ xaxis: { ticksuffix: suffix, showgrid: true, rangemode: "tozero" }, yaxis: { showgrid: false }, margin: { l: 8, r: 48, t: 4, b: 4 } }} />;
}

export function Lines({ x, series, suffix = "%", height = 300, keys, valueField = "shares", yTitle }) {
  const names = Object.keys(series || {});
  const order = keys || names;
  const data = (t) => names.map((name) => ({
    type: "scatter", mode: "lines+markers", name, x, y: series[name][valueField] ?? series[name],
    line: { width: 2, color: slotColor(t, name, order) }, marker: { size: 8, line: { width: 2, color: t.surface } },
    hovertemplate: `${name}: %{y}${suffix}<extra></extra>`,
  }));
  return <Plot ariaLabel="Line chart" data={data} height={height}
    layout={{ hovermode: "x unified", yaxis: { ticksuffix: suffix, rangemode: "tozero", title: { text: yTitle || "" } }, xaxis: { showgrid: false } }} />;
}

export function StackedArea({ x, series, height = 300, slugs = {} }) {
  const names = Object.keys(series || {});
  const data = (t) => names.map((name) => ({
    type: "scatter", mode: "lines", name, x, y: series[name], stackgroup: "one",
    line: { width: 2, color: slotColor(t, slugs[name] || name, names) },
    hovertemplate: `${name}: %{y} jobs<extra></extra>`,
  }));
  return <Plot ariaLabel="Stacked area chart" data={data} height={height} layout={{ hovermode: "x unified", xaxis: { showgrid: false } }} />;
}

export function Heatmap({ x, y, z, suffix = "", height, zTitle }) {
  const data = (t) => [{
    type: "heatmap", x, y, z, colorscale: seqScale(t), xgap: 2, ygap: 2,
    hovertemplate: `%{y} × %{x}: %{z}${suffix}<extra></extra>`,
    colorbar: { thickness: 10, ticksuffix: suffix, title: { text: zTitle || "", side: "right" }, outlinewidth: 0, tickfont: { color: t.text3 } },
  }];
  return <Plot ariaLabel="Heatmap" data={data} height={height || Math.max(260, y.length * 26 + 80)}
    layout={{ xaxis: { showgrid: false, tickangle: -35 }, yaxis: { showgrid: false, autorange: "reversed" } }} />;
}

export function Choropleth({ countries, height = 380 }) {
  const data = (t) => [{
    type: "choropleth", locationmode: "ISO-3", locations: countries.map((c) => c.alpha3), z: countries.map((c) => c.jobs), zmin: 0,
    text: countries.map((c) => c.name || c.code), colorscale: seqScale(t), marker: { line: { color: t.surface, width: 0.5 } },
    hovertemplate: "%{text}: %{z} jobs<extra></extra>", colorbar: { thickness: 10, outlinewidth: 0, tickfont: { color: t.text3 } },
  }];
  return <Plot ariaLabel="World map of job counts" data={data} height={height}
    layout={(() => ({ geo: { showframe: false, showcoastlines: false, projection: { type: "natural earth" }, bgcolor: "rgba(0,0,0,0)",
      showland: true, landcolor: "rgba(127,127,127,0.12)", showcountries: true, countrycolor: "rgba(127,127,127,0.35)" }, margin: { l: 0, r: 0, t: 0, b: 0 } }))()} />;
}

export function BoxByGroup({ groups, slugs = {}, currency, height = 320 }) {
  const names = Object.keys(groups || {});
  const data = (t) => names.map((name) => ({
    type: "box", name, y: groups[name], boxpoints: "outliers", marker: { color: slotColor(t, slugs[name] || name, names), size: 8 },
    line: { width: 2 }, hovertemplate: `${name}: %{y:,.0f} ${currency}<extra></extra>`,
  }));
  return <Plot ariaLabel="Salary distribution" data={data} height={height}
    layout={{ showlegend: names.length > 1, yaxis: { title: { text: `Annual (${currency})` }, rangemode: "tozero" }, xaxis: { showgrid: false } }} />;
}

export function Scatter({ points, currency, height = 320 }) {
  const data = (t) => [{
    type: "scatter", mode: "markers", x: points.map((p) => p.exp), y: points.map((p) => p.value),
    marker: { size: 8, color: t.series[0], opacity: 0.65, line: { width: 1, color: t.surface } },
    text: points.map((p) => p.category), hovertemplate: `%{text}<br>%{x} yrs · %{y:,.0f} ${currency}<extra></extra>`,
  }];
  return <Plot ariaLabel="Salary versus experience" data={data} height={height}
    layout={{ xaxis: { title: { text: "Minimum years of experience" }, rangemode: "tozero" }, yaxis: { title: { text: `Annual (${currency})` }, rangemode: "tozero" } }} />;
}

export function VBar({ labels, values, height = 260, suffix = "" }) {
  const data = (t) => [{ type: "bar", x: labels, y: values, marker: { color: t.series[0], cornerradius: 4 },
    hovertemplate: `%{x}: %{y}${suffix}<extra></extra>` }];
  return <Plot ariaLabel="Bar chart" data={data} height={height} layout={{ xaxis: { showgrid: false }, yaxis: { rangemode: "tozero" } }} />;
}
