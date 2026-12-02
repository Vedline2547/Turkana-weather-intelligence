
import pandas as pd
from pathlib import Path

# Load dataset
path = Path("data/processed/rainfall/turkana_subcounty_monthly_rainfall.csv")
df = pd.read_csv(path)

df["date"] = pd.to_datetime(df["date"])

print("\n========== DATASET VALIDATION ==========")

# Basic information
print("\nDataset shape:", df.shape)
print("Date range:", df["date"].min(), "to", df["date"].max())

# Sub-counties
print("\nSub-counties:")
print(df["subcounty"].unique())

print("\nRecords per sub-county:")
print(df.groupby("subcounty").size())

# Duplicate records
duplicates = df.duplicated(subset=["date", "subcounty"]).sum()
print("\nDuplicate date-subcounty records:", duplicates)

# Expected monthly records
expected_months = pd.date_range(
    start="1981-01-01",
    end="2025-12-01",
    freq="MS"
)

print("\nExpected months:", len(expected_months))
print("Actual unique months:", df["date"].nunique())

# Missing month/sub-county combinations
all_subcounties = df["subcounty"].unique()

expected_index = pd.MultiIndex.from_product(
    [expected_months, all_subcounties],
    names=["date", "subcounty"]
)

actual_index = pd.MultiIndex.from_frame(
    df[["date", "subcounty"]]
)

missing = expected_index.difference(actual_index)

print("Missing month-subcounty combinations:", len(missing))

# Rainfall statistics
print("\nRainfall summary:")
print(df["mean_rainfall_mm"].describe())

print("\nAverage rainfall by sub-county:")
print(
    df.groupby("subcounty")["mean_rainfall_mm"]
    .mean()
    .sort_values(ascending=False)
)

# Pixel count check
print("\nValid pixel count range:")
print(df["valid_pixel_count"].min(), "to", df["valid_pixel_count"].max())

print("\n========== VALIDATION COMPLETE ==========")
