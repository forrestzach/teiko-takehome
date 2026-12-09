# Loblaw Bio: Miraclib Immune Profiling

Analysis of immune cell populations in Loblaw Bio's miraclib clinical trial. The pipeline loads
`cell-count.csv` into a SQLite database and answers four questions:

1. **Part 1:** the database design.
2. **Part 2:** the relative frequency of each cell population in each sample.
3. **Part 3:** responder vs non-responder statistics.
4. **Part 4:** a baseline subset analysis.

An interactive dashboard (React + TypeScript, served by a Python API) shows the results.
**Every number and chart in it comes from a live SQL query against the database**, and each
filter change re-runs the query and the statistics.

## Running it

In GitHub Codespaces (the container in `.devcontainer/` provides Python 3.12):

```bash
make setup      # install dependencies from requirements.txt
make pipeline   # build cell_counts.db and run every analysis
make dashboard  # start the dashboard server on port 8000 (Ctrl+C to stop)
```

**Dashboard link:** http://localhost:8000. In Codespaces, port 8000 is forwarded automatically
and the dashboard opens in a new browser tab. If it doesn't, open it from the **Ports** tab.

| Target | What it does |
|---|---|
| `make setup` | `pip install -r requirements.txt`. Python only: the dashboard frontend is committed already built (`dashboard/dist/`), so Node isn't needed to run anything. |
| `make pipeline` | `python load_data.py` (Part 1: builds `cell_counts.db`). Parts 2–4 are calculated from this database by the dashboard server each time a page or filter is loaded. |
| `make dashboard` | Starts the FastAPI server, which queries `cell_counts.db` live and serves the dashboard. It refuses to start if the pipeline hasn't been run. |
| `make test` | Runs the test suite (61 tests, a few seconds). |

**Running locally** needs Python 3.11+ and `make`. Without `make`, run the commands in the table
above directly. The API also documents itself at http://localhost:8000/docs.

## Part 1: Database schema

```
projects (project_id PK)
   │ 1..n
subjects (subject_id PK, project_id FK, condition, age, sex, treatment, response)
   │ 1..n
samples (sample_id PK, subject_id FK, sample_type, time_from_treatment_start)
   │ 1..n
cell_counts (sample_id FK, population FK, count)   PK = (sample_id, population)
   │ n..1
populations (population PK, display_order)
```

**Why this design**
- **One fact, one place.** A subject's condition, age, sex, treatment and response are the same
  on every one of their sample rows in the CSV. Storing them once in `subjects` avoids repeating
  them three times. `load_data.py` checks this consistency and refuses conflicting input.
- **Cell counts in long format.** `cell_counts` has one row per (sample, population) rather than
  one column per population. The `populations` table lists the valid cell types.
  - Adding a new population (say, regulatory T cells) is one new row in `populations` plus its
    counts, with no schema change.
  - Per-population analysis is a simple `WHERE` or `GROUP BY`.
- **Frequencies are defined once.** The `cell_frequencies` view computes each sample's total and
  each population's percentage with SQL window functions. Every part of the analysis, and the
  dashboard, reads from this view, so the calculation can't drift between them.
- **Constraints protect the data.** The schema enforces:
  - primary and foreign keys
  - no missing values, except `response`, which is NULL by design for untreated subjects
  - sex limited to `M`/`F` and response to `yes`/`no`
  - non-negative counts, ages and time points
  - the right type in every column: the tables are `STRICT`, so text such as `"abc"` in a count
    column is refused. Ordinary SQLite tables would store it, and later sum it as 0.

  The tests confirm each rule actually rejects bad data.
- **A failed load never destroys the existing database.** `load_data.py` builds the new database
  in a temporary file and only swaps it into place once everything has loaded. Before inserting
  anything, it also checks that counts, ages and time points are whole numbers, and names the
  column and samples if they aren't. If the CSV contains bad data, the load fails with a clear
  error and the previous `cell_counts.db` is left as it was.

**How it scales.** With hundreds of projects and thousands of samples, the normalized design
keeps the database small and consistent. Indexes on the filter columns keep cohort queries fast:
condition and treatment on `subjects`, and sample type and time on `samples`. Project metadata
(sponsor, site, dates) becomes new columns on `projects`. New per-sample measurements become new
tables keyed by `sample_id`. Every query uses standard SQL, so the schema moves directly to
PostgreSQL if the data outgrows a single file.

## Part 2: Relative frequencies

For each sample, the five population counts are summed into `total_count`. Each population's
`percentage` is `100 × count / total_count`. The table has one row per sample and population:
10,500 samples × 5 populations = **52,500 rows**, with columns
`sample, total_count, population, count, percentage`. The dashboard pages through the full
table in SQL, and you can filter it by sample, population, project, condition, treatment,
sample type and time point.

## Part 3: Responders vs non-responders

**Cohort:** melanoma patients treated with miraclib, PBMC samples only. This gives 1,968 samples
from 656 patients (331 responders, 325 non-responders). The dashboard starts on this cohort, and
its filters can switch to any condition, treatment, sample type, time point or sex.

**Method**
- **Test.** Each population is compared between responders and non-responders with a two-sided
  **Mann-Whitney U test**, which doesn't assume the percentages follow a bell curve.
- **Correction for multiple tests.** Five populations are tested, so the p-values are adjusted
  with the **Benjamini-Hochberg** false-discovery-rate correction. A difference counts as
  significant when its adjusted p-value is below 0.05.
- **Effect size.** Each test reports the rank-biserial correlation (−1 to 1), so the size of a
  difference is visible, not just whether it exists.
- **Independence check.** Patients give up to three samples (days 0, 7 and 14), so the samples
  are not fully independent. The tests are repeated after averaging each patient's samples, so
  every patient counts once.
- **By time point.** To *predict* response, a difference must be present at day 0, before
  treatment. The same tests are therefore repeated separately for days 0, 7 and 14, with p-values
  adjusted within each day, and shown in the dashboard.
- **Prediction model.** A scikit-learn logistic regression predicts response from the five
  frequencies. It is scored by 5-fold cross-validated ROC AUC (0.5 = chance, 1.0 = perfect). All
  of a patient's samples are kept in the same fold, so the model is always tested on patients it
  has never seen.

**Results (assignment cohort, all samples)**

| Population | Median responders | Median non-responders | Effect size | p-value | Adjusted p |
|---|---|---|---|---|---|
| B cell | 9.43% | 9.79% | −0.050 | 0.056 | 0.139 |
| CD8 T cell | 24.73% | 24.60% | −0.012 | 0.639 | 0.639 |
| **CD4 T cell** | 30.22% | 29.66% | 0.064 | **0.013** | 0.067 |
| NK cell | 14.51% | 14.80% | −0.040 | 0.121 | 0.202 |
| Monocyte | 19.61% | 19.94% | −0.036 | 0.163 | 0.204 |

**Conclusion**
- **CD4 T cells** are the only population that differs between responders and non-responders
  before correction (p = 0.013). Responders have slightly higher frequencies.
- That difference **does not survive multiple-testing correction** (adjusted p = 0.067). The
  per-patient check agrees (p = 0.012, adjusted p = 0.062).
- The effect is small: a rank-biserial correlation of 0.06, and a median difference of about half
  a percentage point.
- The logistic regression scores an AUC of **0.52 ± 0.02**, close to chance.
- **The CD4 difference is not present before treatment.** At day 0, CD4 T cells are essentially
  identical in the two groups (p = 0.80). The difference appears only in samples taken after
  treatment began (day 7: p = 0.03, adjusted 0.15). No population differs at baseline (every
  day-0 adjusted p = 0.89).

| Population | Day 0 p (adj.) | Day 7 p (adj.) | Day 14 p (adj.) |
|---|---|---|---|
| B cell | 0.549 (0.885) | 0.144 (0.240) | 0.014 (0.072) |
| CD8 T cell | 0.514 (0.885) | 0.638 (0.638) | 0.741 (0.741) |
| CD4 T cell | 0.796 (0.885) | 0.030 (0.149) | 0.075 (0.189) |
| NK cell | 0.885 (0.885) | 0.138 (0.240) | 0.315 (0.525) |
| Monocyte | 0.211 (0.885) | 0.484 (0.605) | 0.647 (0.741) |

The boxplots overlap almost completely because variation between patients is much larger than
the difference between the groups. None of these cell frequencies predicts response to miraclib
before treatment. CD4 T cells are better seen as a possible **early on-treatment marker**: a
signal that appears after dosing begins, worth testing in a larger or independent cohort. That
interpretation is still tentative, since no single time point is significant after correction.

## Part 4: Baseline subset

The query selects melanoma PBMC samples at baseline (`time_from_treatment_start = 0`) from
miraclib-treated patients. It finds **656 samples**.

| Samples per project | | Patients by response | | Patients by sex | |
|---|---|---|---|---|---|
| prj1 | 384 | responders | 331 | male | 344 |
| prj3 | 272 | non-responders | 325 | female | 312 |

Response and sex counts are distinct patients; project counts are samples. The queries take their
filters as SQL parameters (`analysis/subsets.py`), so the dashboard can re-run them for any
condition, treatment, sample type or time point.

**Extra question:** *Considering melanoma males of all sample and treatment types, what is the
average number of B cells for responders at time=0?*

**Answer: 10206.15** (485 samples). Run `python b_cell_question.py` after `make pipeline` to
reproduce it. The script computes the average with SQL on `cell_counts.db`, and again with pandas
directly on `cell-count.csv` as an independent check. Both give the same result.

## How the dashboard works

```
Browser (React)  --GET /api/subsets?condition=melanoma&time=0-->  FastAPI (api/main.py)  --SQL-->  cell_counts.db
                 <--------------------- JSON results ------------
```

| Endpoint | Returns |
|---|---|
| `GET /api/options` | The choices for every filter dropdown, read from the database. |
| `GET /api/summary` | Headline counts (projects, subjects, samples, cells). |
| `GET /api/frequencies` | One page of the Part 2 table, filtered and paged in SQL. |
| `GET /api/response-comparison` | Part 3 boxplot data, statistics and model, computed on request. |
| `GET /api/subsets` | Part 4 counts and matching samples. |

**Safety:** filters are passed to SQL as `?` parameters and only known filter names are
accepted (`analysis/filters.py`). Unknown values get a clear `400` error. The server opens the
database read-only.

## Tests

`make test` runs 61 tests. Each one builds its own temporary database from `cell-count.csv`, and
the expected answers are calculated independently from the CSV with pandas.

| File | What it checks |
|---|---|
| `test_schema.py` | **Round-trip:** rebuilding the CSV from the database reproduces it exactly. Also checks row counts, that no records link to missing parents, that each constraint (including missing values and wrong types such as text counts) rejects bad data, that reloading gives the same database, that a failed reload keeps the existing database, and that conflicting subject data is refused. |
| `test_frequencies.py` | Exact column names; 52,500 rows; percentages sum to 100; totals and every percentage match pandas; filtering doesn't change the percentages. |
| `test_statistics.py` | The right cohort; p-values (pooled and day 0) match scipy on CSV-derived data; every time point is covered; adjusted p-values are never smaller than raw ones; the per-patient check counts each patient once; the "no responders" case is handled. |
| `test_subsets.py` | Part 4 counts match pandas, for the assignment's subset and another one. |
| `test_b_cell_question.py` | The B cell answer is 10206.15 from 485 samples, and the database and CSV calculations agree. |
| `test_api.py` | Every endpoint works; changing a filter changes the result, and the new result matches pandas; "All" means no filter; bad values and empty results are handled. |

**CI** (`.github/workflows/ci.yml`) runs on every push. It builds the same container Codespaces
uses and runs `make setup`, `make pipeline` and `make test` inside it. It then starts
`make dashboard` and checks that the page and the live API respond. A second job checks that the
committed frontend build matches the source.

## Code structure

```
load_data.py            Part 1: schema + CSV load (python load_data.py)
b_cell_question.py      the extra B cell question (python b_cell_question.py)
analysis/
  db.py                 paths and database connection
  filters.py            dashboard filters -> safe SQL WHERE clause
  frequencies.py        Part 2 queries
  statistics.py         Part 3: cohort query, Mann-Whitney + BH, per-patient check, model
  subsets.py            Part 4 queries
api/main.py             FastAPI server: the /api endpoints + the built dashboard
dashboard/              React + TypeScript (Vite)
  src/App.tsx           header, summary cards, tabs
  src/api.ts            useApi(): fetches from the API whenever the filters change
  src/types.ts          TypeScript shapes of the API's JSON
  src/components/       one component per tab, plus FilterBar, BoxPlot, BarChart, SummaryCards
  dist/                 the built frontend (committed, so running it needs only Python)
tests/                  pytest suite (see above)
Makefile                setup / pipeline / dashboard / test
```

**Changing the frontend** needs Node 20.19+. Run `cd dashboard && npm ci && npm run dev` while
`make dashboard` is running; the dev server forwards `/api` calls to it. When you're done, run
`make build-dashboard` and commit `dashboard/dist`.
