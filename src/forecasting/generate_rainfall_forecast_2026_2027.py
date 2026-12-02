
from pathlib import Path

import numpy as np
import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

# Historical rainfall dataset (input)
DATA_PATH = (
    ROOT
    / "data"
    / "processed"
    / "rainfall"
    / "turkana_subcounty_monthly_rainfall_1981_2026.csv"
)

# Forecast output directory
OUTPUT_DIR = (
    ROOT
    / "models"
    / "rainfall"
    / "forecasts"
)

# Forecast period
FORECAST_START = "2026-12-01"
FORECAST_MONTHS = 12

# Historical data cutoff
EXPECTED_LAST_DATE = "2026-10-01"

# Required sub-counties
EXPECTED_SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

# Output files
OUTPUT_PATH = (
    OUTPUT_DIR
    / "turkana_subcounty_rainfall_forecast_dec2026_nov2027.csv"
)

SUMMARY_PATH = (
    OUTPUT_DIR
    / "turkana_subcounty_rainfall_forecast_summary_dec2026_nov2027.csv"
)


# ============================================================
# LOAD AND VALIDATE HISTORICAL DATA
# ============================================================

def load_historical_data():

    print("\nLOADING HISTORICAL RAINFALL DATA")
    print("=" * 55)

    if not DATA_PATH.exists():
        raise FileNotFoundError(
            f"Historical dataset not found: {DATA_PATH}"
        )

    df = pd.read_csv(DATA_PATH)

    required_columns = [
        "date",
        "subcounty",
        "mean_rainfall_mm",
    ]

    missing_columns = [
        col for col in required_columns
        if col not in df.columns
    ]

    if missing_columns:
        raise ValueError(
            f"Missing required columns: {missing_columns}"
        )

    df["date"] = pd.to_datetime(
        df["date"],
        errors="coerce"
    )

    df["mean_rainfall_mm"] = pd.to_numeric(
        df["mean_rainfall_mm"],
        errors="coerce"
    )

    if df[required_columns].isnull().any().any():
        raise ValueError(
            "Historical dataset contains missing or invalid values."
        )

    if not np.isfinite(df["mean_rainfall_mm"]).all():
        raise ValueError(
            "Rainfall dataset contains non-finite values."
        )

    if (df["mean_rainfall_mm"] < 0).any():
        raise ValueError(
            "Negative rainfall values detected."
        )

    # Check sub-counties
    actual_subcounties = sorted(
        df["subcounty"].unique().tolist()
    )

    if actual_subcounties != sorted(EXPECTED_SUBCOUNTIES):
        raise ValueError(
            f"Unexpected sub-counties: {actual_subcounties}"
        )

    # Check duplicate records
    duplicates = df.duplicated(
        subset=["date", "subcounty"]
    ).sum()

    if duplicates:
        raise ValueError(
            f"Found {duplicates} duplicate date/sub-county records."
        )

    # Check historical date coverage
    last_date = df["date"].max()

    if last_date != pd.Timestamp(EXPECTED_LAST_DATE):
        raise ValueError(
            f"Expected data through {EXPECTED_LAST_DATE}, "
            f"but found {last_date.date()}."
        )

    # Check monthly continuity and record counts
    expected_dates = pd.date_range(
        start=df["date"].min(),
        end=df["date"].max(),
        freq="MS"
    )

    for subcounty in EXPECTED_SUBCOUNTIES:

        subset = df[df["subcounty"] == subcounty]

        if len(subset) != len(expected_dates):
            raise ValueError(
                f"{subcounty} has {len(subset)} records; "
                f"expected {len(expected_dates)}."
            )

        if not subset["date"].sort_values().reset_index(
            drop=True
        ).equals(
            pd.Series(expected_dates)
        ):
            raise ValueError(
                f"Missing or irregular monthly records for {subcounty}."
            )

    df["year"] = df["date"].dt.year
    df["month"] = df["date"].dt.month

    print(f"Dataset: {DATA_PATH.name}")
    print(f"Records: {len(df)}")
    print(f"Sub-counties: {df['subcounty'].nunique()}")
    print(f"Historical start: {df['date'].min().date()}")
    print(f"Historical end: {last_date.date()}")
    print("Missing values: 0")
    print("Duplicate records: 0")
    print("Validation: PASSED")

    return df


# ============================================================
# GENERATE CLIMATOLOGY FORECAST
# ============================================================

def generate_forecast(df):

    print("\nGENERATING RAINFALL FORECAST")
    print("=" * 55)

    forecast_dates = pd.date_range(
        start=FORECAST_START,
        periods=FORECAST_MONTHS,
        freq="MS"
    )

    records = []

    # Calculate historical average for each calendar month
    # separately for every sub-county.
    climatology = (
        df.groupby(
            ["subcounty", "month"]
        )["mean_rainfall_mm"]
        .mean()
    )

    for subcounty in EXPECTED_SUBCOUNTIES:

        for forecast_date in forecast_dates:

            month = forecast_date.month

            predicted_rainfall = climatology.loc[
                (subcounty, month)
            ]

            records.append({
                "date": forecast_date,
                "year": forecast_date.year,
                "month": forecast_date.month,
                "subcounty": subcounty,
                "predicted_rainfall_mm": round(
                    float(predicted_rainfall), 2
                ),
                "forecast_method": "Seasonal Climatology",
                "historical_data_cutoff": EXPECTED_LAST_DATE,
            })

    forecast_df = pd.DataFrame(records)

    return forecast_df


# ============================================================
# GENERATE SUB-COUNTY SUMMARY
# ============================================================

def generate_summary(forecast_df):

    summary = (
        forecast_df.groupby("subcounty")
        ["predicted_rainfall_mm"]
        .agg(
            mean_monthly_forecast_mm="mean",
            minimum_monthly_forecast_mm="min",
            maximum_monthly_forecast_mm="max",
            total_12_month_climatological_mm="sum",
        )
        .reset_index()
    )

    numeric_columns = [
        "mean_monthly_forecast_mm",
        "minimum_monthly_forecast_mm",
        "maximum_monthly_forecast_mm",
        "total_12_month_climatological_mm",
    ]

    summary[numeric_columns] = summary[numeric_columns].round(2)

    return summary


# ============================================================
# VALIDATE FORECAST
# ============================================================

def validate_forecast(forecast_df):

    print("\nFORECAST VALIDATION")
    print("=" * 55)

    expected_records = FORECAST_MONTHS * len(
        EXPECTED_SUBCOUNTIES
    )

    if len(forecast_df) != expected_records:
        raise ValueError(
            f"Expected {expected_records} records, "
            f"found {len(forecast_df)}."
        )

    if forecast_df.isnull().any().any():
        raise ValueError(
            "Forecast contains missing values."
        )

    if not np.isfinite(
        forecast_df["predicted_rainfall_mm"]
    ).all():
        raise ValueError(
            "Forecast contains non-finite values."
        )

    if (forecast_df["predicted_rainfall_mm"] < 0).any():
        raise ValueError(
            "Negative rainfall forecasts detected."
        )

    if forecast_df.duplicated(
        subset=["date", "subcounty"]
    ).any():
        raise ValueError(
            "Duplicate forecast records detected."
        )

    expected_dates = pd.date_range(
        start=FORECAST_START,
        periods=FORECAST_MONTHS,
        freq="MS"
    )

    actual_dates = pd.DatetimeIndex(
        forecast_df["date"].unique()
    ).sort_values()

    if not actual_dates.equals(expected_dates):
        raise ValueError(
            "Forecast dates do not match the expected period."
        )

    for subcounty in EXPECTED_SUBCOUNTIES:

        count = len(
            forecast_df[
                forecast_df["subcounty"] == subcounty
            ]
        )

        if count != FORECAST_MONTHS:
            raise ValueError(
                f"{subcounty} has {count} forecast records."
            )

    print(f"Forecast records: {len(forecast_df)}")
    print(f"Forecast months: {FORECAST_MONTHS}")
    print(f"Sub-counties: {len(EXPECTED_SUBCOUNTIES)}")
    print("Missing values: 0")
    print("Duplicate records: 0")
    print(
        f"Forecast coverage: "
        f"{actual_dates.min().date()} to "
        f"{actual_dates.max().date()}"
    )
    print("Validation: PASSED")


# ============================================================
# MAIN
# ============================================================

def main():

    OUTPUT_DIR.mkdir(
        parents=True,
        exist_ok=True
    )

    # Load historical dataset
    historical_df = load_historical_data()

    # Generate forecast
    forecast_df = generate_forecast(
        historical_df
    )

    # Validate forecast
    validate_forecast(
        forecast_df
    )

    # Generate summary
    summary_df = generate_summary(
        forecast_df
    )

    # Save forecast
    forecast_df.to_csv(
        OUTPUT_PATH,
        index=False
    )

    # Save summary
    summary_df.to_csv(
        SUMMARY_PATH,
        index=False
    )

    # Display results
    print("\nFORECAST SUMMARY")
    print("=" * 75)

    print(
        summary_df.to_string(
            index=False
        )
    )

    print("\nOUTPUT FILES")
    print("=" * 55)

    print(f"Forecast: {OUTPUT_PATH}")
    print(f"Summary:  {SUMMARY_PATH}")

    print("\nFORECAST GENERATION COMPLETED SUCCESSFULLY")


if __name__ == "__main__":
    main()
