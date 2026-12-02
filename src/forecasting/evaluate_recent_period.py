
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from sklearn.metrics import (
    mean_absolute_error,
    mean_squared_error,
    r2_score,
)

from statsmodels.tsa.holtwinters import ExponentialSmoothing

warnings.filterwarnings("ignore")


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

DATA_PATH = (
    ROOT
    / "data"
    / "processed"
    / "rainfall"
    / "turkana_subcounty_monthly_rainfall.csv"
)

OUTPUT_DIR = (
    ROOT
    / "models"
    / "rainfall"
    / "recent_period_evaluation"
)

DATE_COL = "date"
SUBCOUNTY_COL = "subcounty"
TARGET = "mean_rainfall_mm"

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

MODELS = [
    "Seasonal Climatology",
    "Exponential Smoothing",
]

HORIZONS = [1, 3, 6, 12]

FORECAST_STEPS = 12

# 48 monthly origins, covering four complete years.
# The final origin is December 2024, forecasting through
# December 2025.
ORIGIN_START = "2021-01-01"
ORIGIN_END = "2025-11-01"

# ============================================================
# LOAD AND VALIDATE DATA
# ============================================================

def load_data():

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    required = [
        DATE_COL,
        SUBCOUNTY_COL,
        TARGET,
    ]

    missing = set(required) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {missing}"
        )

    df[DATE_COL] = pd.to_datetime(df[DATE_COL])

    df = df.sort_values(
        [SUBCOUNTY_COL, DATE_COL]
    ).reset_index(drop=True)

    if df.duplicated(
        [DATE_COL, SUBCOUNTY_COL]
    ).any():
        raise ValueError(
            "Duplicate date/sub-county records found."
        )

    if df[TARGET].isna().any():
        raise ValueError(
            "Missing rainfall values found."
        )

    if not np.isfinite(df[TARGET]).all():
        raise ValueError(
            "Non-finite rainfall values found."
        )

    if (df[TARGET] < 0).any():
        raise ValueError(
            "Negative rainfall values found."
        )

    if set(df[SUBCOUNTY_COL].unique()) != set(SUBCOUNTIES):
        raise ValueError(
            "Unexpected sub-county names found."
        )

    expected_months = pd.date_range(
        df[DATE_COL].min(),
        df[DATE_COL].max(),
        freq="MS",
    )

    for subcounty in SUBCOUNTIES:

        subset = df[
            df[SUBCOUNTY_COL] == subcounty
        ].sort_values(DATE_COL)

        actual_months = pd.DatetimeIndex(
            subset[DATE_COL]
        )

        if not actual_months.equals(expected_months):
            raise ValueError(
                f"Incomplete monthly records for {subcounty}"
            )

    print("\nDATA VALIDATION")
    print("=" * 60)

    print("Dataset shape:", df.shape)

    print(
        "Date range:",
        df[DATE_COL].min().date(),
        "to",
        df[DATE_COL].max().date(),
    )

    print("Sub-counties:", len(SUBCOUNTIES))

    print(
        "Records per sub-county:",
        len(expected_months),
    )

    return df


# ============================================================
# SEASONAL CLIMATOLOGY
# ============================================================

def forecast_climatology(
    train,
    future_dates,
    subcounty,
):

    history = train[
        train[SUBCOUNTY_COL] == subcounty
    ]

    monthly_means = history.groupby(
        history[DATE_COL].dt.month
    )[TARGET].mean()

    predictions = []

    for date in future_dates:

        prediction = monthly_means.loc[date.month]

        predictions.append(
            max(0, float(prediction))
        )

    return predictions


# ============================================================
# EXPONENTIAL SMOOTHING
# ============================================================

def forecast_exponential_smoothing(
    train,
    future_dates,
    subcounty,
):

    history = (
        train[
            train[SUBCOUNTY_COL] == subcounty
        ]
        .sort_values(DATE_COL)
        .set_index(DATE_COL)[TARGET]
        .astype(float)
        .asfreq("MS")
    )

    if history.isna().any():
        raise ValueError(
            f"Missing monthly values for {subcounty}"
        )

    model = ExponentialSmoothing(
        history,
        trend=None,
        seasonal="add",
        seasonal_periods=12,
        initialization_method="estimated",
    )

    fitted = model.fit(
        optimized=True
    )

    predictions = fitted.forecast(
        len(future_dates)
    )

    return np.maximum(
        np.asarray(predictions, dtype=float),
        0,
    )


# ============================================================
# METRICS
# ============================================================

def calculate_metrics(
    actual,
    predicted,
):

    actual = np.asarray(
        actual,
        dtype=float,
    )

    predicted = np.asarray(
        predicted,
        dtype=float,
    )

    return {
        "MAE": mean_absolute_error(
            actual,
            predicted,
        ),

        "RMSE": np.sqrt(
            mean_squared_error(
                actual,
                predicted,
            )
        ),

        "R2": r2_score(
            actual,
            predicted,
        ),

        "Samples": len(actual),
    }


# ============================================================
# EVALUATION
# ============================================================

def run_evaluation():

    df = load_data()

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True,
    )

    actual_lookup = df.set_index(
        [DATE_COL, SUBCOUNTY_COL]
    )[TARGET]

    origins = pd.date_range(
        ORIGIN_START,
        ORIGIN_END,
        freq="MS",
    )

    # Confirm every origin has 12 future observations.
    last_date = df[DATE_COL].max()

    origins = [
        origin
        for origin in origins
        if (
            origin + pd.DateOffset(months=11)
        ) <= last_date
    ]

    if len(origins) != 48:
        raise ValueError(
            f"Expected 48 origins, found {len(origins)}. "
            "Check the dataset date range."
        )

    print("\nRECENT-PERIOD EVALUATION")
    print("=" * 60)

    print("Evaluation period: January 2021 - December 2025")
    print("Forecast origins:", len(origins))
    print("Forecast length:", FORECAST_STEPS, "months")
    print("Forecast horizons:", HORIZONS)
    print("Models:", ", ".join(MODELS))

    prediction_records = []

    # ========================================================
    # ROLLING FORECAST ORIGINS
    # ========================================================

    for origin_number, origin in enumerate(
        origins,
        start=1,
    ):

        print(
            f"\nOrigin {origin_number}/48: "
            f"{origin.strftime('%Y-%m')}"
        )

        # Only observations before this origin are available.
        train = df[
            df[DATE_COL] < origin
        ].copy()

        future_dates = pd.date_range(
            start=origin,
            periods=FORECAST_STEPS,
            freq="MS",
        )

        for subcounty in SUBCOUNTIES:

            try:

                climatology_predictions = forecast_climatology(
                    train,
                    future_dates,
                    subcounty,
                )

                smoothing_predictions = (
                    forecast_exponential_smoothing(
                        train,
                        future_dates,
                        subcounty,
                    )
                )

            except Exception as error:

                raise RuntimeError(
                    f"Evaluation failed for "
                    f"{subcounty} at {origin:%Y-%m}: {error}"
                ) from error

            model_predictions = {
                "Seasonal Climatology": climatology_predictions,
                "Exponential Smoothing": smoothing_predictions,
            }

            for model_name, predictions in model_predictions.items():

                for lead, (forecast_date, prediction) in enumerate(
                    zip(future_dates, predictions),
                    start=1,
                ):

                    actual = actual_lookup.loc[
                        (forecast_date, subcounty)
                    ]

                    prediction_records.append({
                        "origin": origin,
                        "forecast_date": forecast_date,
                        "horizon_months": lead,
                        "subcounty": subcounty,
                        "model": model_name,
                        "actual_rainfall_mm": float(actual),
                        "predicted_rainfall_mm": float(prediction),
                    })

    # ========================================================
    # SAVE PREDICTIONS
    # ========================================================

    predictions_df = pd.DataFrame(
        prediction_records
    )

    predictions_path = (
        OUTPUT_DIR
        / "recent_period_predictions.csv"
    )

    predictions_df.to_csv(
        predictions_path,
        index=False,
    )

    # ========================================================
    # CALCULATE METRICS
    # ========================================================

    evaluation_df = predictions_df[
        predictions_df["horizon_months"].isin(HORIZONS)
    ].copy()

    metric_records = []

    # Overall pooled metrics
    for (horizon, model_name), group in evaluation_df.groupby(
        ["horizon_months", "model"]
    ):

        metrics = calculate_metrics(
            group["actual_rainfall_mm"],
            group["predicted_rainfall_mm"],
        )

        metric_records.append({
            "horizon_months": horizon,
            "model": model_name,
            "subcounty": "ALL",
            **metrics,
        })

    # Individual sub-county metrics
    for (
        horizon,
        model_name,
        subcounty,
    ), group in evaluation_df.groupby(
        ["horizon_months", "model", "subcounty"]
    ):

        metrics = calculate_metrics(
            group["actual_rainfall_mm"],
            group["predicted_rainfall_mm"],
        )

        metric_records.append({
            "horizon_months": horizon,
            "model": model_name,
            "subcounty": subcounty,
            **metrics,
        })

    metrics_df = pd.DataFrame(
        metric_records
    )

    metrics_path = (
        OUTPUT_DIR
        / "recent_period_metrics.csv"
    )

    metrics_df.to_csv(
        metrics_path,
        index=False,
    )

    # ========================================================
    # DISPLAY OVERALL RESULTS
    # ========================================================

    overall = metrics_df[
        metrics_df["subcounty"] == "ALL"
    ].copy()

    print("\n\nOVERALL RESULTS")
    print("=" * 75)

    for horizon in HORIZONS:

        result = overall[
            overall["horizon_months"] == horizon
        ].sort_values("RMSE")

        print(
            f"\n{horizon}-MONTH FORECAST HORIZON"
        )

        print(
            result[
                ["model", "MAE", "RMSE", "R2", "Samples"]
            ].round(3).to_string(index=False)
        )

        if not result.empty:

            best = result.iloc[0]

            print(
                f"Best by RMSE: {best['model']} "
                f"(RMSE: {best['RMSE']:.2f} mm)"
            )

    # ========================================================
    # DISPLAY SUB-COUNTY RESULTS
    # ========================================================

    print("\n\nSUB-COUNTY RESULTS")
    print("=" * 75)

    for horizon in HORIZONS:

        print(
            f"\n{horizon}-MONTH HORIZON"
        )

        subset = metrics_df[
            (metrics_df["horizon_months"] == horizon)
            & (metrics_df["subcounty"] != "ALL")
        ]

        print(
            subset[
                ["subcounty", "model", "MAE", "RMSE", "R2"]
            ].round(3).to_string(index=False)
        )

    # ========================================================
    # COMPLETION
    # ========================================================

    print("\n\nFILES SAVED")
    print("=" * 60)

    print(predictions_path)
    print(metrics_path)

    print("\nRecent-period evaluation completed successfully.")


if __name__ == "__main__":
    run_evaluation()
