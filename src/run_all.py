"""Run the whole pipeline end to end.

Order matters: the data has to exist before the database and the analysis can
read it, and the dashboard reads the metrics the analysis steps write. Run with:

    python -m src.run_all
"""

from __future__ import annotations

import time

from src import ab_test, analysis, build_database, churn_model, dashboard, generate_data


def main() -> None:
    steps = [
        ("Generating synthetic data", generate_data.generate),
        ("Building SQLite database", build_database.build),
        ("Running retention and revenue analysis", analysis.run),
        ("Training churn model", churn_model.run),
        ("Analysing the trial-length A/B test", ab_test.run),
        ("Assembling dashboard", dashboard.build),
    ]
    for label, step in steps:
        start = time.perf_counter()
        print(f"-> {label} ...", end=" ", flush=True)
        step()
        print(f"done ({time.perf_counter() - start:.1f}s)")
    print("\nPipeline complete. See the reports/ folder for figures, metrics and the dashboard.")


if __name__ == "__main__":
    main()
