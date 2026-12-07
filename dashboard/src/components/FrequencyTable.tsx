import { useState } from "react";
import { useApi } from "../api";
import { formatNumber, formatPercent, populationLabel } from "../format";
import type { Filters, FrequencyPage, Options } from "../types";
import FilterBar from "./FilterBar";

const PAGE_SIZE = 25;
const NO_FILTERS: Filters = {
  population: "", project: "", condition: "", treatment: "", sample_type: "", time: "",
};

// Part 2: the relative frequency of each cell population in each sample.
// Filtering and paging happen in the database: each change asks the server for one page.
export default function FrequencyTable({ options }: { options: Options }) {
  const [filters, setFilters] = useState<Filters>(NO_FILTERS);
  const [search, setSearch] = useState("");
  const [page, setPage] = useState(1);

  const { data, error, loading } = useApi<FrequencyPage>("/api/frequencies", {
    ...filters,
    search: search.trim(),
    page,
    page_size: PAGE_SIZE,
  });

  // Any new filter or search starts back on page 1.
  function changeFilters(newFilters: Filters) {
    setFilters(newFilters);
    setPage(1);
  }

  const pageCount = data ? Math.max(1, Math.ceil(data.total / PAGE_SIZE)) : 1;

  return (
    <section className="panel">
      <div className="panel-heading">
        <p className="eyebrow">Part 2 · Data overview</p>
        <h2>What is the frequency of each cell type in each sample?</h2>
        <p className="lead">
          Each sample's five population counts are summed into <code>total_count</code>, and each
          population's <code>percentage</code> is its share of that total. There is one row per sample
          and population.
        </p>
      </div>

      <FilterBar
        fields={["population", "project", "condition", "treatment", "sample_type", "time"]}
        options={options}
        values={filters}
        onChange={changeFilters}
      >
        <label className="field">
          <span>Sample</span>
          <input
            type="search"
            placeholder="e.g. sample00042"
            value={search}
            onChange={(e) => {
              setSearch(e.target.value);
              setPage(1);
            }}
          />
        </label>
      </FilterBar>

      {error && <p className="error">{error}</p>}
      {data && (
        <>
          <p className="result-count">
            {formatNumber(data.total)} matching rows {loading && <span className="updating">Updating…</span>}
          </p>
          <div className={loading ? "table-wrap is-loading" : "table-wrap"}>
            <table>
              <thead>
                <tr>
                  <th>sample</th>
                  <th className="num">total_count</th>
                  <th>population</th>
                  <th className="num">count</th>
                  <th className="num">percentage</th>
                </tr>
              </thead>
              <tbody>
                {data.rows.map((row) => (
                  <tr key={`${row.sample}-${row.population}`}>
                    <td className="mono">{row.sample}</td>
                    <td className="num">{formatNumber(row.total_count)}</td>
                    <td title={populationLabel(row.population)}>{row.population}</td>
                    <td className="num">{formatNumber(row.count)}</td>
                    <td className="num">{formatPercent(row.percentage)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
            {data.rows.length === 0 && <p className="empty">No rows match these filters.</p>}
          </div>

          <div className="pager">
            <button className="button-secondary" disabled={page <= 1} onClick={() => setPage(page - 1)}>
              ← Previous
            </button>
            <span>
              Page {formatNumber(page)} of {formatNumber(pageCount)}
            </span>
            <button
              className="button-secondary"
              disabled={page >= pageCount}
              onClick={() => setPage(page + 1)}
            >
              Next →
            </button>
          </div>
        </>
      )}
    </section>
  );
}
