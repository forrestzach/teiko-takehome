"""Run the Part 2-4 analyses against cell_counts.db and save the results as CSV files.

Usage:  python run_pipeline.py   (after `python load_data.py`)

Results are written to outputs/. The dashboard (`make dashboard`) does not use
these files: it queries cell_counts.db live, so its filters can be changed.
"""
import pandas as pd

from analysis import statistics, subsets
from analysis.db import OUTPUT_DIR, connect
from analysis.frequencies import get_frequency_table

pd.set_option("display.width", 160)
pd.set_option("display.max_columns", 20)


def heading(text: str) -> None:
    print(f"\n{'=' * 70}\n{text}\n{'=' * 70}")


def main() -> None:
    OUTPUT_DIR.mkdir(exist_ok=True)
    conn = connect()
    try:
        # ---- Part 2: frequency table -------------------------------------
        heading("Part 2: relative frequency of each population per sample")
        freq = get_frequency_table(conn)
        freq.to_csv(OUTPUT_DIR / "frequency_table.csv", index=False)
        print(freq.head(10).to_string(index=False))
        print(f"... {len(freq):,} rows -> outputs/frequency_table.csv")

        # ---- Part 3: responders vs non-responders ------------------------
        heading("Part 3: responders vs non-responders (melanoma, miraclib, PBMC)")
        part3 = statistics.run_response_analysis(conn, statistics.DEFAULT_FILTERS)
        part3["sample_level"].to_csv(OUTPUT_DIR / "response_stats_samples.csv", index=False)
        part3["subject_level"].to_csv(OUTPUT_DIR / "response_stats_subjects.csv", index=False)
        part3["by_time"].to_csv(OUTPUT_DIR / "response_stats_by_time.csv", index=False)

        cols = ["population", "median_responders", "median_non_responders",
                "effect_size", "p_value", "p_adjusted", "significant"]
        print(f"{part3['n_samples']} samples from {part3['n_subjects']} subjects")
        print("\nAll samples (Mann-Whitney U, Benjamini-Hochberg adjusted):")
        print(part3["sample_level"][cols].to_string(index=False))
        print("\nOne value per subject (mean of their samples):")
        print(part3["subject_level"][cols].to_string(index=False))
        print("\nBy time point (adjusted within each time point; day 0 = before treatment):")
        by_time = (
            part3["by_time"]
            .pivot(index="population", columns="time", values=["p_value", "p_adjusted"])
            .reindex(part3["sample_level"]["population"])  # usual population order
        )
        print(by_time.round(3).to_string())
        significant = part3["sample_level"].query("significant")["population"].tolist()
        print(f"\nSignificant at adjusted p < {statistics.ALPHA}: {', '.join(significant) or 'none'}")
        model = part3["model"]
        print(f"Logistic regression, {model['cv_folds']}-fold CV grouped by subject: "
              f"ROC AUC = {model['auc_mean']:.3f} +/- {model['auc_std']:.3f}")

        # ---- Part 4: baseline subset -------------------------------------
        heading("Part 4: melanoma PBMC baseline samples, miraclib")
        part4 = subsets.run_subset_analysis(conn, subsets.DEFAULT_FILTERS)
        for name, table in part4.items():
            table.to_csv(OUTPUT_DIR / f"baseline_{name}.csv", index=False)
        print(f"Baseline samples: {len(part4['samples'])}")
        for name in ["samples_per_project", "subjects_per_response", "subjects_per_sex"]:
            print(f"\n{name}:")
            print(part4[name].to_string(index=False))

        heading("Done")
        print("CSV results: outputs/")
        print("Interactive dashboard: make dashboard")
    finally:
        conn.close()


if __name__ == "__main__":
    main()
