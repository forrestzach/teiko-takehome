// Small helpers for showing numbers and names consistently.

export function formatPercent(value: number): string {
  return `${value.toFixed(2)}%`;
}

export function formatNumber(value: number): string {
  return value.toLocaleString("en-US");
}

// Very small p-values are easier to read in scientific notation.
export function formatP(p: number): string {
  return p < 0.001 ? p.toExponential(2) : p.toFixed(3);
}

// Turn "cd8_t_cell" into "CD8 T cell" for display.
export function populationLabel(population: string): string {
  const labels: Record<string, string> = {
    b_cell: "B cell",
    cd8_t_cell: "CD8 T cell",
    cd4_t_cell: "CD4 T cell",
    nk_cell: "NK cell",
    monocyte: "Monocyte",
  };
  return labels[population] ?? population;
}

// How a filter value is shown in a dropdown, e.g. time 0 -> "Day 0", sex "F" -> "Female".
export function optionLabel(filter: string, value: string | number): string {
  if (filter === "time") return `Day ${value}`;
  if (filter === "sex") return value === "M" ? "Male" : value === "F" ? "Female" : String(value);
  if (filter === "population") return populationLabel(String(value));
  return String(value);
}
