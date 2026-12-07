import { useEffect, useRef } from "react";
import Plotly from "plotly.js-dist-min";
import { CHART_CONFIG, CHART_FONT, COLORS } from "../chartStyle";

type Props = {
  title: string;
  subtitle: string;
  responders: number[];
  nonResponders: number[];
  yMax: number; // top of the y-axis; shared by every chart so they can be compared
};

// One boxplot comparing responders and non-responders for a single population.
// React gives us an empty <div>; Plotly draws the chart inside it.
export default function BoxPlot({ title, subtitle, responders, nonResponders, yMax }: Props) {
  const chartRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    const chartDiv = chartRef.current;
    if (!chartDiv) return;

    const box = (name: string, values: number[], color: string): Plotly.Data => ({
      type: "box",
      name,
      y: values,
      marker: { color, size: 4, opacity: 0.7 },
      line: { width: 1.5 },
      fillcolor: color + "33", // same colour, mostly transparent
      boxpoints: "outliers",
      hoverinfo: "y",
    });

    const layout: Partial<Plotly.Layout> = {
      title: {
        text: `<b>${title}</b><br><span style="font-size:11px">${subtitle}</span>`,
        font: { size: 14, color: COLORS.text },
        x: 0.02,
        xanchor: "left",
      },
      yaxis: {
        title: { text: "Relative frequency (%)" },
        range: [0, yMax],
        gridcolor: COLORS.grid,
        zeroline: false,
      },
      xaxis: { tickfont: { color: COLORS.text, size: 12 } },
      showlegend: false,
      margin: { t: 76, r: 12, b: 36, l: 56 },
      height: 340,
      paper_bgcolor: "rgba(0,0,0,0)",
      plot_bgcolor: "rgba(0,0,0,0)",
      font: CHART_FONT,
    };

    Plotly.newPlot(
      chartDiv,
      [box("Responders", responders, COLORS.responders), box("Non-responders", nonResponders, COLORS.nonResponders)],
      layout,
      CHART_CONFIG,
    );

    // Clean up the chart when the component is removed (e.g. switching tabs).
    return () => Plotly.purge(chartDiv);
  }, [title, subtitle, responders, nonResponders, yMax]);

  return <div ref={chartRef} className="chart" />;
}
