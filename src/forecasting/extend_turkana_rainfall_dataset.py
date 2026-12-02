
from pathlib import Path
import re

import numpy as np
import pandas as pd
import geopandas as gpd
import rasterio
from rasterio.mask import mask
from shapely.geometry import mapping


# =====================================================
# CONFIGURATION
# =====================================================

ROOT = Path.cwd()

HISTORICAL_FILE = (
    ROOT / "data/processed/rainfall/"
    "turkana_subcounty_monthly_rainfall.csv"
)

RASTER_DIR = ROOT / "data/raw/chirps_2026"

BOUNDARY_FILE = (
    ROOT / "data/geographic/turkana/"
    "turkana_subcounties.geojson"
)

OUTPUT_FILE = (
    ROOT / "data/processed/rainfall/"
    "turkana_subcounty_monthly_rainfall_1981_2026.csv"
)

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

COLUMNS = [
    "date",
    "year",
    "month",
    "subcounty",
    "mean_rainfall_mm",
    "median_rainfall_mm",
    "min_rainfall_mm",
    "max_rainfall_mm",
    "std_rainfall_mm",
    "valid_pixel_count",
]


# =====================================================
# VALIDATE HISTORICAL DATA
# =====================================================

print("=" * 65)
print("EXTENDING TURKANA RAINFALL DATASET")
print("=" * 65)

historical = pd.read_csv(
    HISTORICAL_FILE,
    parse_dates=["date"]
)

if len(historical) != 3240:
    raise ValueError(
        f"Expected 3240 historical records, found {len(historical)}"
    )

if historical["date"].nunique() != 540:
    raise ValueError("Historical dataset should contain 540 months.")

if historical["subcounty"].nunique() != 6:
    raise ValueError("Historical dataset should contain six sub-counties.")

if historical.duplicated(["date", "subcounty"]).any():
    raise ValueError("Duplicate historical date/sub-county records.")

if historical.isna().any().any():
    raise ValueError("Historical dataset contains missing values.")

if set(historical["subcounty"]) != set(SUBCOUNTIES):
    raise ValueError("Historical sub-county names do not match.")

expected_historical_dates = pd.date_range(
    "1981-01-01",
    "2025-12-01",
    freq="MS"
)

if set(historical["date"]) != set(expected_historical_dates):
    raise ValueError("Historical monthly date sequence is incomplete.")

print("Historical dataset: 3,240 records verified.")


# =====================================================
# LOAD AND VALIDATE BOUNDARIES
# =====================================================

gdf = gpd.read_file(BOUNDARY_FILE)

if gdf.crs is None:
    raise ValueError("Boundary file has no CRS.")

if gdf.crs.to_epsg() != 4326:
    gdf = gdf.to_crs("EPSG:4326")

if len(gdf) != 6:
    raise ValueError("Expected six sub-county boundaries.")

if not gdf.geometry.is_valid.all():
    raise ValueError("Invalid boundary geometry detected.")

if gdf.geometry.is_empty.any():
    raise ValueError("Empty boundary geometry detected.")

if set(gdf["adm2_name"]) != set(SUBCOUNTIES):
    raise ValueError("Boundary names do not match historical dataset.")


# =====================================================
# IDENTIFY 2026 RASTERS
# =====================================================

raster_files = sorted(RASTER_DIR.glob("chirps-v3.0.*.tif"))

if len(raster_files) != 10:
    raise ValueError(
        f"Expected 10 rasters, found {len(raster_files)}."
    )

pattern = re.compile(
    r"chirps-v3\.0\.(\d{4})\.(\d{2})\.tif$"
)

expected_dates = pd.date_range(
    "2026-01-01",
    "2026-10-01",
    freq="MS"
)

raster_dates = []

for path in raster_files:
    match = pattern.fullmatch(path.name)

    if not match:
        raise ValueError(f"Unexpected filename: {path.name}")

    year, month = map(int, match.groups())
    raster_dates.append(pd.Timestamp(year, month, 1))

if raster_dates != list(expected_dates):
    raise ValueError("2026 raster monthly sequence is incomplete.")


# =====================================================
# EXTRACT 2026 RAINFALL
# =====================================================

new_records = []

print("\nExtracting 2026 rainfall...")

for index, raster_path in enumerate(raster_files, start=1):

    date = raster_dates[index - 1]

    print(
        f"\n[{index}/10] "
        f"Processing {date:%Y-%m}"
    )

    with rasterio.open(raster_path) as src:

        if src.crs is None or src.crs.to_epsg() != 4326:
            raise ValueError(
                f"Unexpected CRS in {raster_path.name}"
            )

        if src.count != 1:
            raise ValueError(
                f"Expected one raster band: {raster_path.name}"
            )

        if not np.isclose(abs(src.transform.a), 0.05):
            raise ValueError("Unexpected raster resolution.")

        for _, row in gdf.iterrows():

            subcounty = row["adm2_name"]
            geometry = mapping(row.geometry)

            clipped, _ = mask(
                src,
                [geometry],
                crop=True,
                filled=False,
                all_touched=False
            )

            values = np.asarray(
                clipped[0].compressed(),
                dtype=np.float64
            )

            # 2026 rasters use -9999 as an undeclared
            # missing-data sentinel.
            values = values[
                np.isfinite(values) & (values > -9990)
            ]

            if len(values) == 0:
                raise ValueError(
                    f"No valid pixels: {date:%Y-%m}, {subcounty}"
                )

            if np.any(values < 0):
                raise ValueError(
                    f"Unexpected negative rainfall: "
                    f"{date:%Y-%m}, {subcounty}"
                )

            new_records.append({
                "date": date,
                "year": date.year,
                "month": date.month,
                "subcounty": subcounty,
                "mean_rainfall_mm": float(np.mean(values)),
                "median_rainfall_mm": float(np.median(values)),
                "min_rainfall_mm": float(np.min(values)),
                "max_rainfall_mm": float(np.max(values)),
                "std_rainfall_mm": float(np.std(values)),
                "valid_pixel_count": len(values),
            })

        print("  Six sub-counties completed.")


# =====================================================
# COMBINE DATASETS
# =====================================================

new_data = pd.DataFrame(new_records)

historical["date"] = pd.to_datetime(historical["date"])
new_data["date"] = pd.to_datetime(new_data["date"])

combined = pd.concat(
    [historical[COLUMNS], new_data[COLUMNS]],
    ignore_index=True
)

combined = combined.sort_values(
    ["date", "subcounty"]
).reset_index(drop=True)


# =====================================================
# VALIDATE EXTENDED DATASET
# =====================================================

print("\n" + "=" * 65)
print("EXTENDED DATASET VALIDATION")
print("=" * 65)

expected_all_dates = pd.date_range(
    "1981-01-01",
    "2026-10-01",
    freq="MS"
)

if len(new_data) != 60:
    raise ValueError("Expected exactly 60 new records.")

if len(combined) != 3300:
    raise ValueError(
        f"Expected 3300 total records, found {len(combined)}."
    )

if combined["date"].nunique() != 550:
    raise ValueError("Expected 550 unique months.")

if set(combined["date"]) != set(expected_all_dates):
    raise ValueError("Extended monthly sequence is incomplete.")

if combined["subcounty"].nunique() != 6:
    raise ValueError("Expected six sub-counties.")

if combined.duplicated(["date", "subcounty"]).any():
    raise ValueError("Duplicate date/sub-county combinations.")

if combined.isna().any().any():
    raise ValueError("Missing values detected.")

if (combined["mean_rainfall_mm"] < 0).any():
    raise ValueError("Negative rainfall means detected.")

counts = combined.groupby("subcounty").size()

if not (counts == 550).all():
    raise ValueError("Unexpected records per sub-county.")

print("Total records:", len(combined))
print("New 2026 records:", len(new_data))
print("Unique months:", combined["date"].nunique())
print("Sub-counties:", combined["subcounty"].nunique())
print("Records per sub-county:")
print(counts)

print("\nDate coverage:")
print("Start:", combined["date"].min())
print("End:", combined["date"].max())

print("\nMissing values:")
print(combined.isna().sum())

print("\n2026 monthly rainfall:")
print(
    new_data.pivot(
        index="subcounty",
        columns="month",
        values="mean_rainfall_mm"
    ).round(2)
)


# =====================================================
# SAVE NEW DATASET
# =====================================================

OUTPUT_FILE.parent.mkdir(
    parents=True,
    exist_ok=True
)

combined.to_csv(OUTPUT_FILE, index=False)

print("\nSUCCESS: Extended dataset validated.")
print("Saved:", OUTPUT_FILE)
print("=" * 65)
