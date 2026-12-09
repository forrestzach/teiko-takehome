# Teiko Take-home: Miraclib Immune Profiling

## Running Code

Per project requirements, the project is constructed using a Makefile with the following commands in GitHub Codespaces:

```bash
make setup      # install dependencies from requirements.txt
make pipeline   # build cell_counts.db and create schema
make dashboard  # start the dashboard server on port 8000
```

**Dashboard link:** http://localhost:8000. Port 8000 will be forwarded automatically and the dashboard will open in a new tab. If it doesn't open, use the Ports tab.

| Target | Target Explanation |
|---|---|
| `make setup` | Installs Python libraries. |
| `make pipeline` | Builds `cell_counts.db` using schema outlined below. |
| `make dashboard` | Starts the FastAPI server, which serves the dashboard and queries `cell_counts.db` live. |
| `make test` | Runs the test suite of 61 tests validating the database, analyses, and API functionality. |
| `make clean` | Deletes `cell_counts.db`. |
| `make build-dashboard` | Rebuilds the front end and places in `dashboard/dist` to remove Node requirement in Codespace and speed up runtime. |

## Project Overview
### Task
Bob Loblaw of Loblaw Bio is running a clinical trial and needs help understanding how his drug candidate affects immune cell populations. Using Python, FastAPI, TypeScript, and React, Bob is able to analyze and understand the data on a live, interactive dashboard. No data or analyses are precomputed, all tables and charts directly query the database which allows for comprehensive filtering options.

### Assessment Question
Bob also wants to consider melanoma males of all sample and treatment types to find the average number of B cells for responders at time=0, which is **10206.15** (over 485 samples). Reproduce this result with `b_cell_question.py`.

### Engineering Highlights
- **Live Queries** No preprocessing of tables, analyses, or charts. Everything viewed in the tables and charts directly queries the database.
- **Injection Security** All filter values are passed as SQL parameters, never directly pasted into the query. SQL injection attacks are prevented using this methodology.
- **Reusability** Multiple components are designed to be reused, rather than reimplemented. Examples are:
  -  `useApi()` a singule hook used by each part of the dashboard to fetch data and refetch when filters change.
  -  `FilterBar` a React component used in Parts 2-4, simply passes the list of filters needed for a new data selection.
  -  `Pager` a React component used in Parts 2 & 4, paginates data either by showing small queried subsets of a large dataset (Part 2) or showing subsets of a smaller dataset that is queried once and then broken up for easier digestion (Part 4).
-  **Tests** Along with ensuring full end-end functionality, tests ensure that the viewable tables and statistic are working correctly by checking the stats using the raw CSV data with Pandas.
-  **Continuous Integration** GitHub Actions tests the Makefile targets and even starts its own version of dashboard to check everything works correctly.

## Part 1: Data Management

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
- **Single Source of Truth** A subject's condition, age, sex, treatment and response are the same on every one of their sample rows in the CSV. Storing them once in `subjects` avoids repeating them. `load_data.py` checks this consistency and refuses conflicting input.
- **Cell counts in long format.** `cell_counts` has one row per (sample, population) rather than one column per population. The `populations` table lists the valid cell types.
  - Adding a new population (say, regulatory T cells) is one new row in `populations` plus its counts, with no schema change.
  - Per-population analysis is a simple `WHERE` or `GROUP BY`.
- **Constraints protect the data.** The schema enforces:
  - primary and foreign keys
  - no missing values, except `response`, which is NULL by design for untreated subjects
  - sex limited to `M`/`F` and response to `yes`/`no`
  - non-negative counts, ages and time points
  - the correct type in every column: the tables are `STRICT`, so text such as `"abc"` in a count
    column is refused.
  Tests confirm that these constraints actually reject bad data.
- **A failed load never destroys the existing database.** `load_data.py` builds the new database in a temporary file and only swaps it into place once everything has loaded. If the CSV contains bad data, the load fails with a clear error and the previous `cell_counts.db` is left as it was.

## Part 2: Data Overview

For each sample, the five population counts are summed into `total_count`. Each population's `percentage` is `100 × count / total_count`. The table has one row per sample and population: 10,500 samples × 5 populations = **52,500 rows**, with columns `sample, total_count, population, count, percentage`. The dashboard pages through the full table in SQL rather than loading the table in its entirety, and you can filter it by sample, population, project, condition, treatment, sample type and time point.

## Part 3: Statistical Analysis

**Cohort:** melanoma patients treated with miraclib, PBMC samples only. This gives 1,968 samples from 656 patients (331 responders, 325 non-responders). The dashboard starts on this cohort, and its filters can switch to any condition, treatment, sample type, time point or sex.

**Method**
- **Test.** Each population is compared between responders and non-responders with a two-sided **Mann-Whitney U test**, which doesn't assume the percentages follow a bell curve.
- **Correction for multiple tests.** Five populations are tested, so the p-values are adjusted with the **Benjamini-Hochberg** false-discovery-rate correction. A difference counts as significant when its adjusted p-value is below 0.05.
- **Effect size.** Each test reports the rank-biserial correlation (−1 to 1), so the size of a difference is visible, not just whether it exists.
- **Independence check.** Patients give up to three samples (days 0, 7 and 14), so the samples are not fully independent. The tests are repeated after averaging each patient's samples, so every patient counts once.
- **By time point.** To *predict* response, a difference must be present at day 0, before treatment. The same tests are therefore repeated separately for days 0, 7 and 14, with p-values adjusted within each day, and shown in the dashboard.
- **Prediction model.** A scikit-learn logistic regression predicts response from the five frequencies. It is scored by 5-fold cross-validated ROC AUC (0.5 = chance, 1.0 = perfect). All of a patient's samples are kept in the same fold, so the model is always tested on patients it has never seen.

**Results (assignment cohort, all samples)**

| Population | Median responders | Median non-responders | Effect size | p-value | Adjusted p |
|---|---|---|---|---|---|
| B cell | 9.43% | 9.79% | −0.050 | 0.056 | 0.139 |
| CD8 T cell | 24.73% | 24.60% | −0.012 | 0.639 | 0.639 |
| **CD4 T cell** | 30.22% | 29.66% | 0.064 | **0.013** | 0.067 |
| NK cell | 14.51% | 14.80% | −0.040 | 0.121 | 0.202 |
| Monocyte | 19.61% | 19.94% | −0.036 | 0.163 | 0.204 |

**Conclusion**
- **CD4 T cells** are the only population that differs between responders and non-responders before correction (p = 0.013). Responders have slightly higher frequencies.
- That difference **does not survive multiple-testing correction** (adjusted p = 0.067). The per-patient check agrees (p = 0.012, adjusted p = 0.062).
- The effect is small: a rank-biserial correlation of 0.06, and a median difference of about half a percentage point.
- The logistic regression scores an AUC of **0.52 ± 0.02**, close to chance.
- **The CD4 difference is not present before treatment.** At day 0, CD4 T cells are essentially identical in the two groups (p = 0.80). The difference appears only in samples taken after treatment began (day 7: p = 0.03, adjusted 0.15). No population differs at baseline (every day-0 adjusted p = 0.89).

| Population | Day 0 p (adj.) | Day 7 p (adj.) | Day 14 p (adj.) |
|---|---|---|---|
| B cell | 0.549 (0.885) | 0.144 (0.240) | 0.014 (0.072) |
| CD8 T cell | 0.514 (0.885) | 0.638 (0.638) | 0.741 (0.741) |
| CD4 T cell | 0.796 (0.885) | 0.030 (0.149) | 0.075 (0.189) |
| NK cell | 0.885 (0.885) | 0.138 (0.240) | 0.315 (0.525) |
| Monocyte | 0.211 (0.885) | 0.484 (0.605) | 0.647 (0.741) |

The boxplots overlap almost completely because variation between patients is much larger than the difference between the groups. None of these cell frequencies predicts response to miraclib before treatment. CD4 T cells are better seen as a possible **early on-treatment marker**: a signal that appears after dosing begins, worth testing in a larger or independent cohort. That interpretation is still tentative, since no single time point is significant after correction.

## Part 4: Data Subset Analysis

The query selects melanoma PBMC samples at baseline (`time_from_treatment_start = 0`) from miraclib-treated patients. It finds **656 samples**.

| Samples per project | | Patients by response | | Patients by sex | |
|---|---|---|---|---|---|
| prj1 | 384 | responders | 331 | male | 344 |
| prj3 | 272 | non-responders | 325 | female | 312 |

Response and sex counts are distinct patients; project counts are samples. The queries take their filters as SQL parameters (`analysis/subsets.py`), so the dashboard can re-run them for any condition, treatment, sample type or time point.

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
tests/                  pytest suite (61 tests)
Makefile                setup / pipeline / dashboard / test
```

**Changing the frontend** needs Node 20.19+. Run `cd dashboard && npm ci && npm run dev` while `make dashboard` is running; the dev server forwards `/api` calls to it. When you're done, run `make build-dashboard` and commit `dashboard/dist`.
