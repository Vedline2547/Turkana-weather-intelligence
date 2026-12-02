
from pathlib import Path
import warnings

import numpy as np
import pandas as pd

from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score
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

OUTPUT_DIR = ROOT / "models" / "rainfall" / "horizon_evaluation"

TARGET = "mean_rainfall_mm"
DATE_COL = "date"
SUBCOUNTY_COL = "subcounty"

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

HORIZONS = [1, 3, 6, 12]

ORIGIN_START = "2001-01-01"
ORIGIN_END = "2025-01-01"

FORECAST_STEPS = 12

RANDOM_STATE = 42
N_ESTIMATORS = 200


# ============================================================
# LOAD AND VALIDATE DATA
# ============================================================

def load_data():

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    required_columns = [
        DATE_COL,
        SUBCOUNTY_COL,
        TARGET,
    ]

    missing = set(required_columns) - set(df.columns)

    if missing:
        raise ValueError(
            f"Missing columns: {missing}"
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

    found = set(df[SUBCOUNTY_COL].unique())

    if found != set(SUBCOUNTIES):
        raise ValueError(
            f"Unexpected sub-counties: {sorted(found)}"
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
                f"Missing or irregular monthly records for {subcounty}"
            )

    print("\nDATA VALIDATION")
    print("-" * 55)

    print("Dataset shape:", df.shape)

    print(
        "Date range:",
        df[DATE_COL].min(),
        "to",
        df[DATE_COL].max(),
    )

    print("Sub-counties:", len(SUBCOUNTIES))
    print("Records per sub-county:", len(expected_months))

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

    predictions = [
        monthly_means.loc[date.month]
        for date in future_dates
    ]

    return np.maximum(
        np.asarray(predictions, dtype=float),
        0,
    )


# ============================================================
# RANDOM FOREST FEATURE ENGINEERING
# ============================================================

def create_features(data):

    frames = []

    for subcounty in SUBCOUNTIES:

        group = data[
            data[SUBCOUNTY_COL] == subcounty
        ].copy()

        group = group.sort_values(DATE_COL)

        # Historical rainfall lags
        for lag in [1, 2, 3, 6, 12]:

            group[f"lag_{lag}"] = (
                group[TARGET].shift(lag)
            )

        # Historical rolling averages
        for window in [3, 6, 12]:

            group[f"rolling_mean_{window}"] = (
                group[TARGET]
                .shift(1)
                .rolling(window)
                .mean()
            )

        # Calendar features
        group["month"] = group[DATE_COL].dt.month

        group["month_sin"] = np.sin(
            2 * np.pi * group["month"] / 12
        )

        group["month_cos"] = np.cos(
            2 * np.pi * group["month"] / 12
        )

        frames.append(group)

    featured = pd.concat(
        frames,
        ignore_index=True,
    )

    featured = pd.get_dummies(
        featured,
        columns=[SUBCOUNTY_COL],
        dtype=int,
    )

    return featured


FEATURE_COLUMNS = [
    "lag_1",
    "lag_2",
    "lag_3",
    "lag_6",
    "lag_12",
    "rolling_mean_3",
    "rolling_mean_6",
    "rolling_mean_12",
    "month_sin",
    "month_cos",
] + [
    f"subcounty_{name}"
    for name in SUBCOUNTIES
]


# ============================================================
# RANDOM FOREST RECURSIVE FORECAST
# ============================================================

def forecast_random_forest(
    train,
    future_dates,
    subcounty,
):

    featured = create_features(train)

    training_rows = featured.dropna(
        subset=FEATURE_COLUMNS + [TARGET]
    )

    if training_rows.empty:
        raise ValueError(
            "No usable Random Forest training rows."
        )

    model = RandomForestRegressor(
        n_estimators=N_ESTIMATORS,
        max_depth=8,
        min_samples_leaf=2,
        random_state=RANDOM_STATE,
        n_jobs=-1,
    )

    model.fit(
        training_rows[FEATURE_COLUMNS],
        training_rows[TARGET],
    )

    history = train[
        train[SUBCOUNTY_COL] == subcounty
    ].sort_values(DATE_COL)[TARGET].astype(float).tolist()

    predictions = []

    for date in future_dates:

        if len(history) < 12:
            raise ValueError(
                "Insufficient rainfall history."
            )

        features = {
            "lag_1": history[-1],
            "lag_2": history[-2],
            "lag_3": history[-3],
            "lag_6": history[-6],
            "lag_12": history[-12],
            "rolling_mean_3": np.mean(history[-3:]),
            "rolling_mean_6": np.mean(history[-6:]),
            "rolling_mean_12": np.mean(history[-12:]),
            "month_sin": np.sin(
                2 * np.pi * date.month / 12
            ),
            "month_cos": np.cos(
                2 * np.pi * date.month / 12
            ),
        }

        for name in SUBCOUNTIES:

            features[f"subcounty_{name}"] = (
                1 if name == subcounty else 0
            )

        X_future = pd.DataFrame(
            [features],
            columns=FEATURE_COLUMNS,
        )

        prediction = float(
            model.predict(X_future)[0]
        )

        prediction = max(0, prediction)

        predictions.append(prediction)

        # Use the model's prediction for the next step.
        # Never use actual future rainfall.
        history.append(prediction)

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
            f"Missing monthly rainfall values for {subcounty}"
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
# MAIN EVALUATION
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

    # Keep only origins with a complete 12-month
    # forecast window available in the dataset.
    last_available_date = df[DATE_COL].max()

    origins = [
        origin
        for origin in origins
        if (
            origin
            + pd.DateOffset(
                months=FORECAST_STEPS - 1
            )
        ) <= last_available_date
    ]

    if not origins:
        raise ValueError(
            "No valid forecast origins found."
        )

    print("\nFORECAST EVALUATION")
    print("-" * 55)

    print("Number of forecast origins:", len(origins))
    print("First origin:", origins[0].date())
    print("Last origin:", origins[-1].date())
    print("Forecast length:", FORECAST_STEPS, "months")
    print("Evaluation horizons:", HORIZONS)

    predictions_records = []

    for origin_number, origin in enumerate(
        origins,
        start=1,
    ):

        print(
            f"\nOrigin {origin_number}/{len(origins)}: "
            f"{origin.strftime('%Y-%m')}"
        )

        # All observations strictly before the origin.
        train = df[
            df[DATE_COL] < origin
        ].copy()

        future_dates = pd.date_range(
            start=origin,
            periods=FORECAST_STEPS,
            freq="MS",
        )

        if train.empty:
            continue

        for subcounty in SUBCOUNTIES:

            try:

                # Seasonal Climatology
                climatology_predictions = forecast_climatology(
                    train,
                    future_dates,
                    subcounty,
                )

                # Random Forest
                rf_predictions = forecast_random_forest(
                    train,
                    future_dates,
                    subcounty,
                )

                # Exponential Smoothing
                es_predictions = forecast_exponential_smoothing(
                    train,
                    future_dates,
                    subcounty,
                )

            except Exception as error:

                raise RuntimeError(
                    f"Model failure at origin "
                    f"{origin.strftime('%Y-%m')} "
                    f"for {subcounty}: {error}"
                ) from error

            model_predictions = {
                "Seasonal Climatology": climatology_predictions,
                "Random Forest": rf_predictions,
                "Exponential Smoothing": es_predictions,
            }

            for model_name, model_values in model_predictions.items():

                for lead, (target_date, prediction) in enumerate(
                    zip(future_dates, model_values),
                    start=1,
                ):

                    actual = actual_lookup.loc[
                        (target_date, subcounty)
                    ]

                    predictions_records.append({
                        "origin": origin,
                        "forecast_date": target_date,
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
        predictions_records
    )

    predictions_path = (
        OUTPUT_DIR
        / "forecast_horizon_predictions.csv"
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

    metrics_records = []

    # Overall metrics
    for (horizon, model_name), group in evaluation_df.groupby(
        ["horizon_months", "model"]
    ):

        metrics = calculate_metrics(
            group["actual_rainfall_mm"],
            group["predicted_rainfall_mm"],
        )

        metrics_records.append({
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

        metrics_records.append({
            "horizon_months": horizon,
            "model": model_name,
            "subcounty": subcounty,
            **metrics,
        })

    metrics_df = pd.DataFrame(
        metrics_records
    )

    metrics_path = (
        OUTPUT_DIR
        / "forecast_horizon_metrics.csv"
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

    print("\n\nOVERALL FORECAST RESULTS")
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

            winner = result.iloc[0]

            print(
                f"Best by RMSE: {winner['model']} "
                f"(RMSE: {winner['RMSE']:.2f} mm)"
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
    print("-" * 55)

    print(predictions_path)
    print(metrics_path)

    print("\nEvaluation completed successfully.")


if __name__ == "__main__":
    run_evaluation()
