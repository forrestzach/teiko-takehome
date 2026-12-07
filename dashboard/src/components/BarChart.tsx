import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";
import { CHART_CONFIG, CHART_FONT, COLORS } from "../chartStyle";

type Props = {
  labels: string[]; // one per bar, e.g. ["prj1", "prj3"]
  values: number[]; // the bar heights, same order as labels
  valueName: string; // shown when hovering, e.g. "samples"
};

// A simple bar chart with the value written on each bar.
export default function BarChart({ labels, values, valueName }: Props) {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const chartDiv = chartRef.current;
    if (!chartDiv) return;

    const bars: Plotly.Data = {
      type: "bar",
      x: labels,
      y: values,
      text: values.map((v) => v.toLocaleString("en-US")),
      textposition: "outside",
      cliponaxis: false,
      textfont: { color: COLORS.text, size: 13 },
      marker: { color: COLORS.brand },
      hovertemplate: `%{x}: %{y:,} ${valueName}<extra></extra>`,
    };

    const layout: Partial<Plotly.Layout> = {
      bargap: 0.6, // slimmer bars
      yaxis: { gridcolor: COLORS.grid, zeroline: false, rangemode: "tozero", automargin: true },
      xaxis: { tickfont: { color: COLORS.text, size: 12 } },
      margin: { t: 24, r: 8, b: 32, l: 44 },
      height: 220,
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: CHART_FONT,
    };

    Plotly.newPlot(chartDiv, [bars], layout, CHART_CONFIG);
    return () => Plotly.purge(chartDiv);
  }, [labels, values, valueName]);

  return <div ref={chartRef} className="chart" />;
}
