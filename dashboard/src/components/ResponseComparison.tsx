import { useState } from "react";
import { useApi } from "../api";
import { formatNumber, formatP, formatPercent, populationLabel } from "../format";
import type { Filters, Options, ResponseComparison as ResponseData, StatsRow, TimeStatsRow } from "../types";
import BoxPlot from "./BoxPlot";
import FilterBar from "./FilterBar";

// The assignment's Part 3 cohort: melanoma, miraclib, PBMC, all time points, both sexes.
const ASSIGNMENT_FILTERS: Filters = {
  condition: "melanoma", treatment: "miraclib", sample_type: "PBMC", time: "", sex: "",
};

// A label for one row of the statistics table: text plus colour, never colour alone.
function Verdict({ row, alpha }: { row: StatsRow; alpha: number }) {
  if (row.p_adjusted < alpha) return <span className="badge badge-strong">Significant</span>;
  if (row.p_value < alpha) return <span className="badge badge-weak">Only before correction</span>;
  return <span className="badge">Not significant</span>;
}

// A table of Mann-Whitney U results, one row per population.
function StatsTable({ rows, alpha }: { rows: StatsRow[]; alpha: number }) {
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Population</th>
            <th className="num">n (resp. / non-resp.)</th>
            <th className="num">Median responders</th>
            <th className="num">Median non-responders</th>
            <th className="num">Effect size</th>
            <th className="num">p-value</th>
            <th className="num">Adjusted p (BH)</th>
            <th>Result</th>
          </tr>
        </thead>
        <tbody>
          {rows.map((row) => (
            <tr key={row.population}>
              <td>{populationLabel(row.population)}</td>
              <td className="num">
                {formatNumber(row.n_responders)} / {formatNumber(row.n_non_responders)}
              </td>
              <td className="num">{formatPercent(row.median_responders)}</td>
              <td className="num">{formatPercent(row.median_non_responders)}</td>
              <td className="num">{row.effect_size.toFixed(3)}</td>
              <td className="num">{formatP(row.p_value)}</td>
              <td className="num">{formatP(row.p_adjusted)}</td>
              <td>
                <Verdict row={row} alpha={alpha} />
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// One cell of the time point table: p-value, adjusted p-value, and a label if it's below alpha.
function TimeCell({ row, alpha }: { row: StatsRow; alpha: number }) {
  return (
    <td className="num">
      p = {formatP(row.p_value)}
      <div className="cell-detail">adj. {formatP(row.p_adjusted)}</div>
      {row.p_value < alpha && <Verdict row={row} alpha={alpha} />}
    </td>
  );
}

// Rows = populations; columns = all time points pooled, then each time point on its own.
function ByTimeTable({ pooled, byTime, alpha }: { pooled: StatsRow[]; byTime: TimeStatsRow[]; alpha: number }) {
  const times = [...new Set(byTime.map((row) => row.time))].sort((a, b) => a - b);
  return (
    <div className="table-wrap">
      <table>
        <thead>
          <tr>
            <th>Population</th>
            <th className="num">All time points</th>
            {times.map((time) => (
              <th key={time} className="num">
                Day {time}
                {time === 0 && " (before treatment)"}
              </th>
            ))}
          </tr>
        </thead>
        <tbody>
          {pooled.map((pooledRow) => (
            <tr key={pooledRow.population}>
              <td>{populationLabel(pooledRow.population)}</td>
              <TimeCell row={pooledRow} alpha={alpha} />
              {times.map((time) => {
                const row = byTime.find((r) => r.time === time && r.population === pooledRow.population);
                return row ? <TimeCell key={time} row={row} alpha={alpha} /> : <td key={time} className="num">—</td>;
              })}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

// For populations flagged in the pooled analysis: do they already differ before treatment (day 0)?
function baselineSentence(flagged: StatsRow[], byTime: TimeStatsRow[], alpha: number): string {
  const times = new Set(byTime.map((row) => row.time));
  if (flagged.length === 0 || times.size < 2 || !times.has(0)) return "";

  const sentences = flagged.map((pooledRow) => {
    const name = populationLabel(pooledRow.population);
    const baseline = byTime.find((r) => r.time === 0 && r.population === pooledRow.population);
    if (!baseline) return "";
    return baseline.p_value < alpha
      ? ` ${name} already differs at baseline (day 0, p = ${formatP(baseline.p_value)}), so it could be a pre-treatment predictor.`
      : ` At baseline (day 0, before treatment) ${name} shows no difference (p = ${formatP(baseline.p_value)}), so it is not a pre-treatment predictor: the difference only appears in samples taken after treatment began.`;
  });
  return sentences.join("");
}

// Part 3: compare responders vs non-responders. Every filter change re-runs the statistics on the server.
export default function ResponseComparison({ options }: { options: Options }) {
  const [filters, setFilters] = useState<Filters>(ASSIGNMENT_FILTERS);
  const { data, error, loading } = useApi<ResponseData>("/api/response-comparison", filters);

  return (
    <section className="panel">
      <div className="panel-heading">
        <p className="eyebrow">Part 3 · Statistical analysis</p>
        <h2>Do cell population frequencies differ between responders and non-responders?</h2>
        <p className="lead">
          Each population is compared with a two-sided Mann-Whitney U test, and the p-values are
          adjusted for multiple testing with the Benjamini-Hochberg method. A difference counts as
          significant when its adjusted p-value is below 0.05. The assignment's cohort is melanoma
          patients on miraclib, PBMC samples only; change the filters to explore other groups.
        </p>
      </div>

      <FilterBar
        fields={["condition", "treatment", "sample_type", "time", "sex"]}
        options={options}
        values={filters}
        onChange={setFilters}
        onReset={() => setFilters(ASSIGNMENT_FILTERS)}
      />

      {error && <p className="error">{error}</p>}
      {data && (
        <div className={loading ? "is-loading" : ""}>
          <p className="result-count">
            {formatNumber(data.n_samples)} samples from {formatNumber(data.n_subjects)} patients ·{" "}
            {formatNumber(data.n_responder_samples)} responder and{" "}
            {formatNumber(data.n_non_responder_samples)} non-responder samples
            {loading && <span className="updating">Updating…</span>}
          </p>

          {data.message ? (
            <p className="notice">{data.message}</p>
          ) : (
            <ResponseResults data={data} />
          )}
        </div>
      )}
    </section>
  );
}

// Everything below the filters, once there are two groups to compare.
function ResponseResults({ data }: { data: ResponseData }) {
  const { alpha, model } = data;
  const significant = data.sample_level.filter((row) => row.p_adjusted < alpha);
  const nominal = data.sample_level.filter((row) => row.p_value < alpha && row.p_adjusted >= alpha);

  // One y-axis for all charts, so populations can be compared by eye:
  // from 0 to the largest value in any chart, rounded up to the next multiple of 5.
  const allValues = data.boxplot.flatMap((box) => [...box.responders, ...box.non_responders]);
  const yMax = Math.ceil(Math.max(...allValues) / 5) * 5;

  return (
    <>
      <div className="callout">
        <strong>Finding</strong>
        <p>
          {significant.length > 0
            ? `${significant.map((r) => populationLabel(r.population)).join(", ")} differ${significant.length === 1 ? "s" : ""} significantly between responders and non-responders (adjusted p < ${alpha}).`
            : `No population differs significantly between responders and non-responders after correcting for multiple testing.`}
          {nominal.length > 0 &&
            ` ${nominal.map((r) => `${populationLabel(r.population)} (p = ${formatP(r.p_value)}, adjusted p = ${formatP(r.p_adjusted)})`).join(", ")} ${nominal.length === 1 ? "is" : "are"} below ${alpha} before correction only: a lead worth following up rather than a confirmed difference.`}
          {baselineSentence([...significant, ...nominal], data.by_time, alpha)}
        </p>
      </div>

      <h3>Relative frequencies by response</h3>
      <div className="legend">
        <span className="legend-item">
          <span className="swatch swatch-responders" /> Responders
        </span>
        <span className="legend-item">
          <span className="swatch swatch-non-responders" /> Non-responders
        </span>
      </div>
      <div className="chart-grid">
        {data.boxplot.map((box) => {
          const stats = data.sample_level.find((row) => row.population === box.population)!;
          return (
            <div key={box.population} className="chart-card">
              <BoxPlot
                title={populationLabel(box.population)}
                subtitle={`p = ${formatP(stats.p_value)} · adjusted p = ${formatP(stats.p_adjusted)}`}
                responders={box.responders}
                nonResponders={box.non_responders}
                yMax={yMax}
              />
            </div>
          );
        })}
      </div>

      <h3>Statistics: all samples</h3>
      <p className="note">
        Effect size is the rank-biserial correlation, from −1 to 1. Positive means responders tend to
        have a higher frequency; values near 0 mean the two groups overlap almost completely.
      </p>
      <StatsTable rows={data.sample_level} alpha={alpha} />

      <h3>Check: one value per patient</h3>
      <p className="note">
        Patients can give several samples over time, so those samples are not fully independent.
        Here each patient's samples are averaged first, so every patient counts once. If the
        conclusion matches the table above, it does not depend on the repeated samples.
      </p>
      <StatsTable rows={data.subject_level} alpha={alpha} />

      {new Set(data.by_time.map((row) => row.time)).size > 1 && (
        <>
          <h3>By time point: is there a difference before treatment?</h3>
          <p className="note">
            To predict who will respond, a difference has to be there at day 0, before the drug is
            given. Differences that only appear at later days are more likely effects of the
            treatment. Each time point is tested on its own, with p-values adjusted within that time
            point.
          </p>
          <ByTimeTable pooled={data.sample_level} byTime={data.by_time} alpha={alpha} />
        </>
      )}

      <h3>Can these frequencies predict response?</h3>
      {model ? (
        <>
          <p className="note">
            A logistic regression model was trained on the population frequencies and tested with{" "}
            {model.cv_folds}-fold cross-validation. Each patient's samples stay in a single fold, so
            the model is always tested on patients it has not seen.
          </p>
          <div className="model-row">
            <div className="stat-tile">
              <span className="stat-value">{model.auc_mean.toFixed(3)}</span>
              <span className="stat-label">
                Mean ROC AUC (± {model.auc_std.toFixed(3)})
                <br />
                0.5 = coin flip · 1.0 = perfect
              </span>
            </div>
            <p className="model-verdict">
              {model.auc_mean < 0.6
                ? "Close to chance: these frequencies alone do not predict response."
                : "The frequencies carry some predictive signal."}
              <br />
              <span className="note">
                {formatNumber(model.n_samples)} samples from {formatNumber(model.n_subjects)} patients.
                Fold AUCs: {model.auc_scores.map((s) => s.toFixed(3)).join(", ")}.
              </span>
            </p>
            <table className="compact">
              <thead>
                <tr>
                  <th>Population</th>
                  <th className="num">Coefficient</th>
                </tr>
              </thead>
              <tbody>
                {model.coefficients.map((c) => (
                  <tr key={c.population}>
                    <td>{populationLabel(c.population)}</td>
                    <td className="num">{c.coefficient.toFixed(3)}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
          <p className="note">
            Coefficients use standardized inputs. Positive means a higher frequency pushes the
            prediction toward "responder".
          </p>
        </>
      ) : (
        <p className="notice">
          Too few patients in each group to cross-validate a model for these filters.
        </p>
      )}
    </>
  );
}
