import { useState } from "react";
import { useApi } from "./api";
import FrequencyTable from "./components/FrequencyTable";
import ResponseComparison from "./components/ResponseComparison";
import SubsetAnalysis from "./components/SubsetAnalysis";
import SummaryCards from "./components/SummaryCards";
import type { Options } from "./types";

// The three tabs, one per part of the analysis.
const TABS = [
  { id: "frequencies", label: "Cell frequencies", part: "Part 2" },
  { id: "response", label: "Responders vs non-responders", part: "Part 3" },
  { id: "subsets", label: "Baseline subset", part: "Part 4" },
];

export default function App() {
  // Which tab is showing. Clicking a tab button changes this, and React re-renders.
  const [activeTab, setActiveTab] = useState("frequencies");
  // The choices for every filter dropdown, loaded once from the database.
  const { data: options, error } = useApi<Options>("/api/options");

  return (
    <div className="app">
      <header className="site-header">
        <div className="header-inner">
          <div className="brand">
            <span className="brand-mark">LB</span>
            <span className="brand-name">Loblaw Bio</span>
          </div>
          <h1>Miraclib Immune Profiling</h1>
          <p className="subtitle">
            How the miraclib drug candidate relates to immune cell populations in trial patients.
            Every number below is queried live from the trial database.
          </p>
          <SummaryCards />
          <nav className="tabs">
            {TABS.map((tab) => (
              <button
                key={tab.id}
                className={tab.id === activeTab ? "tab active" : "tab"}
                onClick={() => setActiveTab(tab.id)}
              >
                <span className="tab-part">{tab.part}</span>
                {tab.label}
              </button>
            ))}
          </nav>
        </div>
      </header>

      <main className="content">
        {error && <p className="error">Could not reach the dashboard server: {error}</p>}
        {options && activeTab === "frequencies" && <FrequencyTable options={options} />}
        {options && activeTab === "response" && <ResponseComparison options={options} />}
        {options && activeTab === "subsets" && <SubsetAnalysis options={options} />}
      </main>
    </div>
  );
}
