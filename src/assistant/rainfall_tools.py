
from pathlib import Path

import pandas as pd


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parents[2]

HISTORICAL_FILE = (
    ROOT / "data" / "processed" / "rainfall"
    / "turkana_subcounty_monthly_rainfall_1981_2026.csv"
)

FORECAST_FILE = (
    ROOT / "models" / "rainfall" / "forecasts"
    / "turkana_subcounty_rainfall_forecast_dec2026_nov2027.csv"
)


# ============================================================
# LOAD DATA
# ============================================================

def load_rainfall_data():
    if not HISTORICAL_FILE.exists():
        raise FileNotFoundError(
            f"Historical dataset not found: {HISTORICAL_FILE}"
        )

    if not FORECAST_FILE.exists():
        raise FileNotFoundError(
            f"Forecast dataset not found: {FORECAST_FILE}"
        )

    historical = pd.read_csv(HISTORICAL_FILE)
    forecast = pd.read_csv(FORECAST_FILE)

    historical["date"] = pd.to_datetime(historical["date"])
    forecast["date"] = pd.to_datetime(forecast["date"])

    historical["subcounty"] = historical["subcounty"].str.strip()
    forecast["subcounty"] = forecast["subcounty"].str.strip()

    return historical, forecast


# ============================================================
# HISTORICAL RAINFALL LOOKUP
# ============================================================

def get_historical_rainfall(subcounty, year, month):
    historical, _ = load_rainfall_data()

    result = historical[
        (historical["subcounty"].str.lower() == subcounty.strip().lower())
        & (historical["year"] == int(year))
        & (historical["month"] == int(month))
    ]

    if result.empty:
        return None

    row = result.iloc[0]

    return {
        "subcounty": row["subcounty"],
        "year": int(row["year"]),
        "month": int(row["month"]),
        "mean_rainfall_mm": round(
            float(row["mean_rainfall_mm"]), 2
        ),
        "median_rainfall_mm": round(
            float(row["median_rainfall_mm"]), 2
        ),
        "min_rainfall_mm": round(
            float(row["min_rainfall_mm"]), 2
        ),
        "max_rainfall_mm": round(
            float(row["max_rainfall_mm"]), 2
        ),
    }


# ============================================================
# FORECAST RAINFALL LOOKUP
# ============================================================

def get_forecast_rainfall(subcounty, year, month):
    _, forecast = load_rainfall_data()

    result = forecast[
        (forecast["subcounty"].str.lower() == subcounty.strip().lower())
        & (forecast["year"] == int(year))
        & (forecast["month"] == int(month))
    ]

    if result.empty:
        return None

    row = result.iloc[0]

    return {
        "subcounty": row["subcounty"],
        "year": int(row["year"]),
        "month": int(row["month"]),
        "predicted_rainfall_mm": round(
            float(row["predicted_rainfall_mm"]), 2
        ),
        "forecast_method": row["forecast_method"],
        "historical_data_cutoff": row["historical_data_cutoff"],
    }


# ============================================================
# SUB-COUNTY COMPARISON
# ============================================================

def compare_subcounty_rainfall(year, month):
    historical, _ = load_rainfall_data()

    result = historical[
        (historical["year"] == int(year))
        & (historical["month"] == int(month))
    ].copy()

    if result.empty or result["subcounty"].nunique() != 6:
        return None

    result = result.sort_values(
        "mean_rainfall_mm",
        ascending=False
    )

    return [
        {
            "subcounty": row["subcounty"],
            "mean_rainfall_mm": round(
                float(row["mean_rainfall_mm"]), 2
            ),
        }
        for _, row in result.iterrows()
    ]


# ============================================================
# ANNUAL RAINFALL BY SUB-COUNTY
# ============================================================

def get_annual_subcounty_rainfall(year):
    historical, _ = load_rainfall_data()

    result = historical[
        historical["year"] == int(year)
    ].copy()

    if result.empty:
        return None

    # Only compare complete calendar years.
    month_counts = result.groupby("subcounty")["month"].nunique()

    complete_subcounties = month_counts[
        month_counts == 12
    ].index

    result = result[
        result["subcounty"].isin(complete_subcounties)
    ]

    if result["subcounty"].nunique() != 6:
        return None

    annual = (
        result.groupby("subcounty")["mean_rainfall_mm"]
        .sum()
        .reset_index()
        .sort_values("mean_rainfall_mm", ascending=False)
    )

    return [
        {
            "subcounty": row["subcounty"],
            "annual_rainfall_mm": round(
                float(row["mean_rainfall_mm"]), 2
            ),
        }
        for _, row in annual.iterrows()
    ]


# ============================================================
# LONG-TERM MONTHLY CLIMATOLOGY
# ============================================================

def get_monthly_rainfall_climatology(subcounty=None):
    historical, _ = load_rainfall_data()

    if subcounty:
        historical = historical[
            historical["subcounty"].str.lower()
            == subcounty.strip().lower()
        ]

    if historical.empty:
        return None

    result = (
        historical.groupby("month")["mean_rainfall_mm"]
        .mean()
        .reset_index()
        .sort_values("mean_rainfall_mm", ascending=False)
    )

    return [
        {
            "month": int(row["month"]),
            "mean_rainfall_mm": round(
                float(row["mean_rainfall_mm"]), 2
            ),
        }
        for _, row in result.iterrows()
    ]


# ============================================================
# HISTORICAL RAINFALL TREND
# ============================================================

def get_subcounty_annual_trend(subcounty):
    historical, _ = load_rainfall_data()

    result = historical[
        historical["subcounty"].str.lower()
        == subcounty.strip().lower()
    ].copy()

    if result.empty:
        return None

    annual = (
        result.groupby("year")
        .agg(
            total_rainfall_mm=("mean_rainfall_mm", "sum"),
            months_recorded=("month", "nunique"),
        )
        .reset_index()
    )

    # Exclude incomplete calendar years.
    annual = annual[
        annual["months_recorded"] == 12
    ].copy()

    if annual.empty:
        return None

    annual = annual.sort_values("year")

    return [
        {
            "year": int(row["year"]),
            "total_rainfall_mm": round(
                float(row["total_rainfall_mm"]), 2
            ),
        }
        for _, row in annual.iterrows()
    ]
