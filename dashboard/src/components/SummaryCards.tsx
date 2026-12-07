import { useApi } from "../api";
import { formatNumber } from "../format";
import type { Summary } from "../types";

// Headline counts for the whole database, shown in the page header.
export default function SummaryCards() {
  const { data } = useApi<Summary>("/api/summary");
  if (!data) return null;

  const cards = [
    { label: "Projects", value: data.projects },
    { label: "Subjects", value: data.subjects },
    { label: "Samples", value: data.samples },
    { label: "Cells counted", value: data.cells },
  ];

  return (
    <div className="summary-cards">
      {cards.map((card) => (
        <div key={card.label} className="summary-card">
          <span className="summary-value">{formatNumber(card.value)}</span>
          <span className="summary-label">{card.label}</span>
        </div>
      ))}
    </div>
  );
}
