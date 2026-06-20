"""Predict month-to-month churn for monthly-plan subscribers.

The task is framed one subscriber-month at a time: given what a subscriber did
this month and who they are, will they cancel at the end of the month? Annual
plans are left out because their cancellation is a once-a-year renewal decision,
not a monthly one, so mixing them in would blur the question.

Two models are trained on the same features:

  * logistic regression, kept for its readable coefficients, which say how each
    factor pushes churn up or down
  * gradient boosting, kept for accuracy

The train/test split is grouped by user, so every month of a given subscriber
sits on the same side of the split and the model cannot memorise individuals.

run() saves an ROC chart and a churn-driver chart, writes churn_metrics.json,
and returns the metrics.
"""

from __future__ import annotations

import json

import numpy as np
import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import average_precision_score, roc_auc_score, roc_curve
from sklearn.model_selection import GroupShuffleSplit
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

from src import config, data, plotting

NUMERIC_FEATURES = [
    "tenure_month", "minutes_watched", "days_active", "lessons_completed",
    "quizzes_taken", "prev_minutes_watched", "prev_days_active",
    "delta_minutes_watched", "delta_days_active", "is_first_month",
]
CATEGORICAL_FEATURES = [
    "acquisition_channel", "country", "device", "age_band", "trial_group",
]
USAGE_COLUMNS = ["minutes_watched", "days_active", "lessons_completed", "quizzes_taken"]


def build_features(users: pd.DataFrame, activity: pd.DataFrame) -> pd.DataFrame:
    """Assemble one row per monthly-plan subscriber-month with lag and trend features.

    The lag and the change-since-last-month columns are the point of this step:
    a drop in activity from one month to the next is the clearest early sign that
    someone is about to leave, and a single month's snapshot cannot show it.
    """
    df = activity.merge(users, on="user_id")
    df = df[df["plan"] == "Monthly"].copy()
    df = df.sort_values(["user_id", "tenure_month"])

    grouped = df.groupby("user_id", sort=False)
    for col in USAGE_COLUMNS:
        df[f"prev_{col}"] = grouped[col].shift(1)
        df[f"delta_{col}"] = df[col] - df[f"prev_{col}"]

    # The first month of each subscriber has no previous month. Mark it, then
    # fill the previous value with the current one (no change) so the rows stay.
    df["is_first_month"] = df["prev_minutes_watched"].isna().astype(int)
    for col in USAGE_COLUMNS:
        df[f"prev_{col}"] = df[f"prev_{col}"].fillna(df[col])
        df[f"delta_{col}"] = df[f"delta_{col}"].fillna(0)

    df["churn"] = df["churned_this_month"].astype(int)
    return df


def _preprocessor() -> ColumnTransformer:
    return ColumnTransformer([
        ("numeric", StandardScaler(), NUMERIC_FEATURES),
        ("categorical", OneHotEncoder(handle_unknown="ignore"), CATEGORICAL_FEATURES),
    ])


def _plot_roc(y_test, scores: dict) -> None:
    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(6.2, 5.2))
    for (name, proba), colour in zip(scores.items(),
                                     [plotting.PALETTE["primary"], plotting.PALETTE["accent"]]):
        fpr, tpr, _ = roc_curve(y_test, proba)
        auc = roc_auc_score(y_test, proba)
        ax.plot(fpr, tpr, color=colour, linewidth=2, label=f"{name} (AUC {auc:.3f})")
    ax.plot([0, 1], [0, 1], color=plotting.PALETTE["neutral"], linestyle="--", linewidth=1)
    ax.set_xlabel("False positive rate")
    ax.set_ylabel("True positive rate")
    ax.set_title("Churn model ROC curve (held-out subscribers)")
    ax.legend(loc="lower right")
    plotting.save(fig, "churn_roc.png")


def _plot_drivers(names, coefficients, top: int = 12) -> list:
    """Horizontal bar chart of the logistic-regression churn drivers."""
    order = np.argsort(np.abs(coefficients))[::-1][:top]
    names = [_pretty(names[i]) for i in order]
    values = coefficients[order]

    plotting.set_style()
    fig, ax = plotting.plt.subplots(figsize=(8, 5.2))
    colours = [plotting.PALETTE["negative"] if v > 0 else plotting.PALETTE["positive"]
               for v in values]
    ax.barh(names, values, color=colours)
    ax.axvline(0, color="#4a4a4a", linewidth=0.8)
    ax.set_title("What moves churn (logistic-regression coefficients)")
    ax.set_xlabel("Lowers churn        <-- log-odds -->        raises churn")
    ax.invert_yaxis()
    plotting.save(fig, "churn_drivers.png")
    return [{"feature": n, "coefficient": round(float(v), 3)} for n, v in zip(names, values)]


def _pretty(name: str) -> str:
    """Tidy the encoded feature names for the chart."""
    name = name.replace("numeric__", "").replace("categorical__", "")
    return name.replace("_", " ")


def run() -> dict:
    config.ensure_dirs()
    users = data.load_users()
    activity = data.load_activity()
    df = build_features(users, activity)

    X = df[NUMERIC_FEATURES + CATEGORICAL_FEATURES]
    y = df["churn"].to_numpy()
    groups = df["user_id"].to_numpy()

    splitter = GroupShuffleSplit(n_splits=1, test_size=0.25, random_state=config.RANDOM_SEED)
    train_idx, test_idx = next(splitter.split(X, y, groups))
    X_train, X_test = X.iloc[train_idx], X.iloc[test_idx]
    y_train, y_test = y[train_idx], y[test_idx]

    # Logistic regression with balanced class weights, because only about one
    # subscriber-month in twelve ends in a cancellation.
    logistic = Pipeline([
        ("pre", _preprocessor()),
        ("model", LogisticRegression(max_iter=1000, class_weight="balanced")),
    ])
    logistic.fit(X_train, y_train)
    logistic_proba = logistic.predict_proba(X_test)[:, 1]

    gradient = Pipeline([
        ("pre", _preprocessor()),
        ("model", HistGradientBoostingClassifier(random_state=config.RANDOM_SEED)),
    ])
    gradient.fit(X_train, y_train)
    gradient_proba = gradient.predict_proba(X_test)[:, 1]

    _plot_roc(y_test, {"Logistic regression": logistic_proba, "Gradient boosting": gradient_proba})

    feature_names = logistic.named_steps["pre"].get_feature_names_out()
    coefficients = logistic.named_steps["model"].coef_[0]
    top_drivers = _plot_drivers(feature_names, coefficients)

    metrics = {
        "rows_used": int(len(df)),
        "subscribers": int(df["user_id"].nunique()),
        "churn_base_rate": round(float(y.mean()), 3),
        "test_subscribers": int(df.iloc[test_idx]["user_id"].nunique()),
        "logistic_roc_auc": round(float(roc_auc_score(y_test, logistic_proba)), 3),
        "gradient_roc_auc": round(float(roc_auc_score(y_test, gradient_proba)), 3),
        "logistic_avg_precision": round(float(average_precision_score(y_test, logistic_proba)), 3),
        "gradient_avg_precision": round(float(average_precision_score(y_test, gradient_proba)), 3),
        "top_drivers": top_drivers,
    }
    with open(config.REPORTS_DIR / "churn_metrics.json", "w", encoding="utf-8") as handle:
        json.dump(metrics, handle, indent=2)
    return metrics


if __name__ == "__main__":
    results = run()
    print("Churn model complete. Figures saved to", config.FIGURES_DIR)
    for key, value in results.items():
        if key != "top_drivers":
            print(f"  {key:24s}: {value}")
    print("  top drivers:")
    for driver in results["top_drivers"][:6]:
        print(f"    {driver['feature']:30s} {driver['coefficient']:+.3f}")
