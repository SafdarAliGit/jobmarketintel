import Plotly from "plotly.js-dist-min";
import createPlotlyComponent from "react-plotly.js/factory";
import { useEffect, useState } from "react";

const PlotComponent = createPlotlyComponent(Plotly);

function readTokens() {
  const s = getComputedStyle(document.documentElement);
  const v = (n) => s.getPropertyValue(n).trim();
  return {
    text: v("--text"), text2: v("--text-2"), text3: v("--text-3"), grid: v("--grid"), surface: v("--surface"),
    border: v("--border"),
    series: [1, 2, 3, 4, 5, 6, 7, 8].map((i) => v(`--series-${i}`)),
    dark: s.colorScheme === "dark" || document.documentElement.dataset.theme === "dark" ||
      (!document.documentElement.dataset.theme && window.matchMedia?.("(prefers-color-scheme: dark)").matches),
  };
}

export function useTheme() {
  const [t, setT] = useState(() => (typeof window === "undefined" ? null : readTokens()));
  useEffect(() => {
    const update = () => setT(readTokens());
    const mo = new MutationObserver(update);
    mo.observe(document.documentElement, { attributes: true, attributeFilter: ["data-theme"] });
    const mq = window.matchMedia?.("(prefers-color-scheme: dark)");
    mq?.addEventListener?.("change", update);
    return () => { mo.disconnect(); mq?.removeEventListener?.("change", update); };
  }, []);
  return t;
}

// Sequential single-hue blue ramp (light -> dark), reversed for dark surfaces' "near zero recedes".
export const SEQ_LIGHT = ["#cde2fb", "#9ec5f4", "#6da7ec", "#3987e5", "#256abf", "#184f95", "#0d366b"];
export const SEQ_DARK = ["#1f2f45", "#184f95", "#1c5cab", "#2a78d6", "#5598e7", "#86b6ef", "#cde2fb"];

export function seqScale(t) {
  const steps = t?.dark ? SEQ_DARK : SEQ_LIGHT;
  return steps.map((c, i) => [i / (steps.length - 1), c]);
}

export default function Plot({ data, layout = {}, height = 320, ariaLabel }) {
  const t = useTheme();
  if (!t) return null;
  const axis = { gridcolor: t.grid, linecolor: t.border, zerolinecolor: t.border, tickfont: { color: t.text3, size: 11 },
    title: { font: { color: t.text2, size: 12 } }, automargin: true };
  const base = {
    paper_bgcolor: "rgba(0,0,0,0)", plot_bgcolor: "rgba(0,0,0,0)",
    font: { family: "ui-sans-serif, system-ui, sans-serif", color: t.text2, size: 12 },
    margin: { l: 8, r: 16, t: 8, b: 8 }, height,
    hoverlabel: { bgcolor: t.surface, bordercolor: t.border, font: { color: t.text, size: 12 } },
    legend: { orientation: "h", y: -0.18, font: { color: t.text2 } },
    xaxis: { ...axis, ...(layout.xaxis || {}) }, yaxis: { ...axis, ...(layout.yaxis || {}) },
    bargap: 0.25,
  };
  return (
    <div role="img" aria-label={ariaLabel}>
      <PlotComponent
        data={typeof data === "function" ? data(t) : data}
        layout={{ ...base, ...layout, xaxis: base.xaxis, yaxis: base.yaxis }}
        config={{ displaylogo: false, responsive: true, topojsonURL: "/topojson/",
          modeBarButtonsToRemove: ["lasso2d", "select2d", "autoScale2d", "toggleSpikelines"], toImageButtonOptions: { format: "png", scale: 2 } }}
        style={{ width: "100%" }}
        useResizeHandler
      />
    </div>
  );
}
