
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score


# ============================================================
# CONFIGURATION
# ============================================================

PROJECT_ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    PROJECT_ROOT
    / "data"
    / "processed"
    / "rainfall"
    / "turkana_subcounty_monthly_rainfall.csv"
)

OUTPUT_DIR = PROJECT_ROOT / "models" / "rainfall"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

TRAIN_END_YEAR = 2020
TEST_START_YEAR = 2021

TARGET = "mean_rainfall_mm"

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

RANDOM_STATE = 42


# ============================================================
# LOAD AND CHECK DATA
# ============================================================

def load_data():
    if not DATA_PATH.exists():
        raise FileNotFoundError(f"Dataset not found: {DATA_PATH}")

    df = pd.read_csv(DATA_PATH)

    required_columns = [
        "date",
        "subcounty",
        TARGET,
    ]

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(f"Missing required columns: {missing}")

    df["date"] = pd.to_datetime(df["date"])
    df[TARGET] = pd.to_numeric(df[TARGET], errors="coerce")

    df = df.dropna(subset=["date", "subcounty", TARGET])
    df = df.sort_values(["subcounty", "date"]).reset_index(drop=True)

    if df.duplicated(["date", "subcounty"]).any():
        raise ValueError("Duplicate date/subcounty records found.")

    found = set(df["subcounty"].unique())
    expected = set(SUBCOUNTIES)

    if found != expected:
        raise ValueError(
            f"Unexpected sub-counties. Found: {found}"
        )

    print("\nDATASET LOADED")
    print("-" * 50)
    print("Shape:", df.shape)
    print("Date range:", df["date"].min(), "to", df["date"].max())
    print("Sub-counties:", sorted(found))

    return df


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(actual, predicted):
    actual = np.asarray(actual)
    predicted = np.asarray(predicted)

    return {
        "MAE": mean_absolute_error(actual, predicted),
        "RMSE": np.sqrt(mean_squared_error(actual, predicted)),
        "R2": r2_score(actual, predicted),
    }


# ============================================================
# SEASONAL CLIMATOLOGY BASELINE
# ============================================================

def seasonal_climatology(train, test):
    monthly_means = (
        train.groupby(["subcounty", "month"])[TARGET]
        .mean()
        .to_dict()
    )

    predictions = test.copy()

    predictions["predicted_rainfall_mm"] = predictions.apply(
        lambda row: monthly_means[
            (row["subcounty"], row["month"])
        ],
        axis=1,
    )

    predictions["model"] = "Seasonal Climatology"

    return predictions


# ============================================================
# RANDOM FOREST FEATURES
# ============================================================

def create_features(df):
    result = df.copy()

    result["month"] = result["date"].dt.month

    # Cyclical month representation
    result["month_sin"] = np.sin(
        2 * np.pi * result["month"] / 12
    )

    result["month_cos"] = np.cos(
        2 * np.pi * result["month"] / 12
    )

    grouped = result.groupby("subcounty")[TARGET]

    # Historical rainfall lags
    for lag in [1, 2, 3, 6, 12]:
        result[f"lag_{lag}"] = grouped.shift(lag)

    # Trailing averages, excluding the current month
    for window in [3, 6, 12]:
        result[f"rolling_mean_{window}"] = (
            result.groupby("subcounty")[TARGET]
            .transform(
                lambda series: series.shift(1).rolling(window).mean()
            )
        )

    # One-hot encode sub-counties
    result = pd.get_dummies(
        result,
        columns=["subcounty"],
        dtype=int,
    )

    return result



def train_random_forest(df):
    featured = create_features(df)

    train = featured[
        featured["date"].dt.year <= TRAIN_END_YEAR
    ].copy()

    test = featured[
        featured["date"].dt.year >= TEST_START_YEAR
    ].copy()

    excluded = [
        "date",
        TARGET,
        "year",
        "month",
        "median_rainfall_mm",
        "min_rainfall_mm",
        "max_rainfall_mm",
        "std_rainfall_mm",
        "valid_pixel_count",
    ]

    feature_columns = [
        column for column in featured.columns
        if column not in excluded
    ]

    train = train.dropna(subset=feature_columns)
    test = test.dropna(subset=feature_columns)

    X_train = train[feature_columns]
    y_train = train[TARGET]

    X_test = test[feature_columns]

    model = RandomForestRegressor(
        n_estimators=400,
        max_depth=12,
        min_samples_split=5,
        min_samples_leaf=2,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    model.fit(X_train, y_train)

    predictions = test["date"].to_frame().copy()

    # Recover sub-county labels from the original dataset
    predictions["subcounty"] = test[
        [f"subcounty_{name}" for name in SUBCOUNTIES]
    ].idxmax(axis=1).str.replace("subcounty_", "", regex=False)

    predictions[TARGET] = test[TARGET].values

    predictions["predicted_rainfall_mm"] = (
        model.predict(X_test).clip(min=0)
    )

    predictions["model"] = "Random Forest"

    joblib.dump(
        {
            "model": model,
            "feature_columns": feature_columns,
        },
        OUTPUT_DIR / "random_forest_model.joblib",
    )

    return predictions[
        [
            "date",
            "subcounty",
            TARGET,
            "predicted_rainfall_mm",
            "model",
        ]
    ]


# ============================================================
# EXPONENTIAL SMOOTHING
# ============================================================


def exponential_smoothing(df):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    all_predictions = []

    for subcounty in SUBCOUNTIES:

        subset = df[
            df["subcounty"] == subcounty
        ].sort_values("date")

        train = subset[
            subset["date"].dt.year <= TRAIN_END_YEAR
        ]

        test = subset[
            subset["date"].dt.year >= TEST_START_YEAR
        ]

        history = train[TARGET].to_numpy(dtype=float).tolist()
        predictions = []

        for actual_value in test[TARGET].to_numpy(dtype=float):

            model = ExponentialSmoothing(
                history,
                trend=None,
                seasonal="add",
                seasonal_periods=12,
                initialization_method="estimated",
            )

            fitted = model.fit(optimized=True)

            forecast = float(fitted.forecast(1)[0])
            predictions.append(max(0, forecast))

            # Add the newly observed month for the next forecast
            history.append(float(actual_value))

        subcounty_predictions = test[
            ["date", "subcounty", TARGET]
        ].copy()

        subcounty_predictions["predicted_rainfall_mm"] = predictions
        subcounty_predictions["model"] = "Exponential Smoothing"

        all_predictions.append(subcounty_predictions)

    return pd.concat(all_predictions, ignore_index=True)



# ============================================================
# EVALUATION
# ============================================================

def evaluate_predictions(predictions):

    overall_results = []
    subcounty_results = []

    for model_name, model_data in predictions.groupby("model"):

        overall = calculate_metrics(
            model_data[TARGET],
            model_data["predicted_rainfall_mm"],
        )

        overall_results.append({
            "model": model_name,
            "subcounty": "ALL",
            **overall,
        })

        for subcounty, group in model_data.groupby("subcounty"):

            metrics = calculate_metrics(
                group[TARGET],
                group["predicted_rainfall_mm"],
            )

            subcounty_results.append({
                "model": model_name,
                "subcounty": subcounty,
                **metrics,
            })

    results = pd.DataFrame(
        overall_results + subcounty_results
    )

    results.to_csv(
        OUTPUT_DIR / "model_evaluation_results.csv",
        index=False,
    )

    predictions.to_csv(
        OUTPUT_DIR / "model_predictions_2021_2025.csv",
        index=False,
    )

    return results


# ============================================================
# MAIN
# ============================================================

def main():

    print("\nTURKANA WEATHER INTELLIGENCE")
    print("RAINFALL MODEL COMPARISON")
    print("=" * 60)

    df = load_data()

    df["month"] = df["date"].dt.month

    train = df[
        df["date"].dt.year <= TRAIN_END_YEAR
    ].copy()

    test = df[
        df["date"].dt.year >= TEST_START_YEAR
    ].copy()

    print("\nTRAINING PERIOD:")
    print(train["date"].min(), "to", train["date"].max())

    print("\nTEST PERIOD:")
    print(test["date"].min(), "to", test["date"].max())

    print("\nRunning Seasonal Climatology...")
    climatology_predictions = seasonal_climatology(
        train, test
    )

    print("Running Random Forest...")
    rf_predictions = train_random_forest(df)

    print("Running Exponential Smoothing...")
    es_predictions = exponential_smoothing(df)

    predictions = pd.concat(
        [
            climatology_predictions[
                ["date", "subcounty", TARGET,
                 "predicted_rainfall_mm", "model"]
            ],
            rf_predictions,
            es_predictions,
        ],
        ignore_index=True,
    )

    results = evaluate_predictions(predictions)

    print("\nOVERALL MODEL PERFORMANCE")
    print("=" * 60)

    overall = results[
        results["subcounty"] == "ALL"
    ].sort_values("RMSE")

    print(overall.round(3).to_string(index=False))

    print("\nSUB-COUNTY PERFORMANCE")
    print("=" * 60)

    print(
        results[
            results["subcounty"] != "ALL"
        ].round(3).to_string(index=False)
    )

    print("\nFILES SAVED:")
    print(OUTPUT_DIR / "model_evaluation_results.csv")
    print(OUTPUT_DIR / "model_predictions_2021_2025.csv")
    print(OUTPUT_DIR / "random_forest_model.joblib")

    print("\nMODEL COMPARISON COMPLETED.")


if __name__ == "__main__":
    main()
