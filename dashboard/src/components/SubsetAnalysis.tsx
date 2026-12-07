import { useState } from "react";
import { useApi } from "../api";
import { formatNumber, optionLabel } from "../format";
import type { Filters, Options, SubsetSummary } from "../types";
import BarChart from "./BarChart";
import FilterBar from "./FilterBar";

// The assignment's Part 4 subset: melanoma PBMC samples at baseline (day 0) from miraclib patients.
const ASSIGNMENT_FILTERS: Filters = {
  condition: "melanoma", treatment: "miraclib", sample_type: "PBMC", time: "0",
};

// Listing thousands of rows slows the page down, so the sample list stops here.
const MAX_LISTED = 500;

// Part 4: explore a subset of samples. Every filter change re-runs the queries on the server.
export default function SubsetAnalysis({ options }: { options: Options }) {
  const [filters, setFilters] = useState<Filters>(ASSIGNMENT_FILTERS);
  const { data, error, loading } = useApi<SubsetSummary>("/api/subsets", filters);

  return (
    <section className="panel">
      <div className="panel-heading">
        <p className="eyebrow">Part 4 · Data subset analysis</p>
        <h2>Early treatment effects: which samples are in the subset?</h2>
        <p className="lead">
          The assignment's subset is melanoma PBMC samples at baseline (day 0) from patients treated
          with miraclib. Project counts are samples; response and sex count each patient once.
        </p>
      </div>

      <FilterBar
        fields={["condition", "treatment", "sample_type", "time"]}
        options={options}
        values={filters}
        onChange={setFilters}
        onReset={() => setFilters(ASSIGNMENT_FILTERS)}
      />

      {error && <p className="error">{error}</p>}
      {data && (
        <div className={loading ? "is-loading" : ""}>
          <div className="hero">
            <span className="hero-number">{formatNumber(data.n_samples)}</span>
            <span className="hero-label">
              samples match these filters
              {loading && <span className="updating">Updating…</span>}
            </span>
          </div>

          {data.n_samples === 0 ? (
            <p className="notice">No samples match these filters.</p>
          ) : (
            <>
              <div className="card-grid">
                <div className="chart-card">
                  <h3>Samples per project</h3>
                  <BarChart
                    labels={data.samples_per_project.map((r) => r.project)}
                    values={data.samples_per_project.map((r) => r.n_samples)}
                    valueName="samples"
                  />
                </div>
                <div className="chart-card">
                  <h3>Patients by response</h3>
                  <BarChart
                    labels={data.subjects_per_response.map((r) => r.response)}
                    values={data.subjects_per_response.map((r) => r.n_subjects)}
                    valueName="patients"
                  />
                </div>
                <div className="chart-card">
                  <h3>Patients by sex</h3>
                  <BarChart
                    labels={data.subjects_per_sex.map((r) => r.sex)}
                    values={data.subjects_per_sex.map((r) => r.n_subjects)}
                    valueName="patients"
                  />
                </div>
              </div>

              <h3>Matching samples</h3>
              {data.samples.length > MAX_LISTED && (
                <p className="note">
                  Showing the first {formatNumber(MAX_LISTED)} of {formatNumber(data.samples.length)}.
                </p>
              )}
              <div className="table-wrap scroll">
                <table>
                  <thead>
                    <tr>
                      <th>sample</th>
                      <th>subject</th>
                      <th>project</th>
                      <th>response</th>
                      <th>sex</th>
                      <th>sample type</th>
                      <th>time point</th>
                    </tr>
                  </thead>
                  <tbody>
                    {data.samples.slice(0, MAX_LISTED).map((s) => (
                      <tr key={s.sample}>
                        <td className="mono">{s.sample}</td>
                        <td className="mono">{s.subject}</td>
                        <td>{s.project}</td>
                        <td>{s.response ?? "—"}</td>
                        <td>{optionLabel("sex", s.sex)}</td>
                        <td>{s.sample_type}</td>
                        <td>{optionLabel("time", s.time)}</td>
                      </tr>
                    ))}
                  </tbody>
                </table>
              </div>
            </>
          )}
        </div>
      )}
    </section>
  );
}
