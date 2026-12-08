"""Part 3: compare cell population frequencies between responders and non-responders."""
import sqlite3

import pandas as pd
from scipy.stats import false_discovery_control, mannwhitneyu
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import StratifiedGroupKFold, cross_val_score
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

from analysis.db import get_populations
from analysis.filters import build_where

ALPHA = 0.05  # significance threshold, applied to the adjusted p-values
CV_FOLDS = 5

# The assignment's Part 3 cohort. The dashboard starts here but can change any of them.
DEFAULT_FILTERS = {"condition": "melanoma", "treatment": "miraclib", "sample_type": "PBMC"}

# Relative frequencies (Part 2) joined to sample and subject details.
COHORT_SQL = """
SELECT f.sample, s.subject_id AS subject, sub.response,
       s.time_from_treatment_start AS time, f.population, f.percentage
FROM cell_frequencies AS f
JOIN samples     AS s   ON s.sample_id    = f.sample
JOIN subjects    AS sub ON sub.subject_id = s.subject_id
JOIN populations AS p   ON p.population   = f.population
{where}
ORDER BY f.sample, p.display_order
"""


def get_response_cohort(conn: sqlite3.Connection, filters: dict) -> pd.DataFrame:
    """Long-format frequencies for every matching sample that has a response (yes/no)."""
    where_sql, params = build_where(filters, fixed_conditions=("sub.response IS NOT NULL",))
    return pd.read_sql_query(COHORT_SQL.format(where=where_sql), conn, params=params)


def compare_responders(cohort: pd.DataFrame, populations: list[str]) -> pd.DataFrame:
    """Mann-Whitney U test per population, with Benjamini-Hochberg correction.

    The Mann-Whitney U test compares two groups without assuming the values are
    normally distributed. Testing several populations at once raises the chance
    of a false positive, so p-values are adjusted with Benjamini-Hochberg.
    """
    rows = []
    for population in populations:
        values = cohort[cohort["population"] == population]
        responders = values.loc[values["response"] == "yes", "percentage"]
        non_responders = values.loc[values["response"] == "no", "percentage"]
        test = mannwhitneyu(responders, non_responders, alternative="two-sided")
        n1, n2 = len(responders), len(non_responders)
        rows.append({
            "population": population,
            "n_responders": n1,
            "n_non_responders": n2,
            "median_responders": responders.median(),
            "median_non_responders": non_responders.median(),
            "median_difference": responders.median() - non_responders.median(),
            "u_statistic": test.statistic,
            # Rank-biserial correlation: -1 to 1, positive = responders tend to be higher.
            "effect_size": 2 * test.statistic / (n1 * n2) - 1,
            "p_value": test.pvalue,
        })
    results = pd.DataFrame(rows)
    results["p_adjusted"] = false_discovery_control(results["p_value"], method="bh")
    results["significant"] = results["p_adjusted"] < ALPHA
    return results


def compare_by_time(cohort: pd.DataFrame, populations: list[str]) -> pd.DataFrame:
    """The same comparison run separately at each time point (day 0, 7, 14...).

    A marker that could pick patients before treatment has to differ at day 0,
    before the drug is given. Later time points show whether differences only
    appear once treatment has started. P-values are adjusted within each time point.
    """
    results = []
    for time in sorted(cohort["time"].unique()):
        at_time = cohort[cohort["time"] == time]
        if at_time["response"].nunique() < 2:
            continue  # need both responders and non-responders at this time point
        stats = compare_responders(at_time, populations)
        stats.insert(0, "time", int(time))
        results.append(stats)
    return pd.concat(results, ignore_index=True) if results else pd.DataFrame()


def subject_level(cohort: pd.DataFrame) -> pd.DataFrame:
    """Average each subject's samples so every subject counts once (independence check)."""
    return cohort.groupby(["subject", "response", "population"], as_index=False)["percentage"].mean()


def train_response_model(cohort: pd.DataFrame, populations: list[str]) -> dict | None:
    """Logistic regression predicting response from the population percentages.

    Cross-validation keeps all of a subject's samples in the same fold, so the
    model is always scored on patients it has never seen. Returns None when
    there are too few patients in a group to split into CV_FOLDS folds.
    """
    wide = cohort.pivot_table(
        index=["sample", "subject", "response"], columns="population", values="percentage"
    ).reset_index()
    subjects_per_group = wide.drop_duplicates("subject")["response"].value_counts()
    if subjects_per_group.min() < CV_FOLDS:
        return None

    X = wide[populations]
    y = (wide["response"] == "yes").astype(int)
    model = make_pipeline(StandardScaler(), LogisticRegression(max_iter=1000))
    folds = StratifiedGroupKFold(n_splits=CV_FOLDS, shuffle=True, random_state=42)
    auc_scores = cross_val_score(model, X, y, groups=wide["subject"], cv=folds, scoring="roc_auc")

    model.fit(X, y)  # refit on all data to report coefficients
    return {
        "n_samples": len(wide),
        "n_subjects": int(wide["subject"].nunique()),
        "cv_folds": CV_FOLDS,
        "auc_scores": [round(float(s), 4) for s in auc_scores],
        "auc_mean": round(float(auc_scores.mean()), 4),
        "auc_std": round(float(auc_scores.std()), 4),
        "coefficients": [
            {"population": p, "coefficient": round(float(c), 4)}
            for p, c in zip(populations, model[-1].coef_[0])
        ],
    }


def run_response_analysis(conn: sqlite3.Connection, filters: dict) -> dict:
    """Everything Part 3 shows, for one set of filters.

    If the filters leave no responders or no non-responders, `message` explains
    why and the result lists are empty.
    """
    populations = get_populations(conn)
    cohort = get_response_cohort(conn, filters)
    samples = cohort.drop_duplicates("sample")
    group_sizes = samples["response"].value_counts()
    result = {
        "alpha": ALPHA,
        "n_samples": len(samples),
        "n_subjects": int(samples["subject"].nunique()),
        "n_responder_samples": int(group_sizes.get("yes", 0)),
        "n_non_responder_samples": int(group_sizes.get("no", 0)),
        "message": None,
        "boxplot": [],
        "sample_level": pd.DataFrame(),
        "subject_level": pd.DataFrame(),
        "by_time": pd.DataFrame(),
        "model": None,
    }
    if result["n_responder_samples"] == 0 or result["n_non_responder_samples"] == 0:
        result["message"] = (
            "These filters leave no samples to compare: both responders and non-responders "
            "are needed. (Untreated subjects have no response data.)"
        )
        return result

    for population in populations:
        values = cohort[cohort["population"] == population]
        result["boxplot"].append({
            "population": population,
            "responders": values.loc[values["response"] == "yes", "percentage"].round(3).tolist(),
            "non_responders": values.loc[values["response"] == "no", "percentage"].round(3).tolist(),
        })
    result["sample_level"] = compare_responders(cohort, populations)
    result["subject_level"] = compare_responders(subject_level(cohort), populations)
    result["by_time"] = compare_by_time(cohort, populations)
    result["model"] = train_response_model(cohort, populations)
    return result
