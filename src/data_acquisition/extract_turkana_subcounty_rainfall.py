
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

PROJECT_ROOT = Path.cwd()

RASTER_DIR = PROJECT_ROOT / "data/raw/chirps"

BOUNDARY_FILE = (
    PROJECT_ROOT /
    "data/geographic/turkana/turkana_subcounties.geojson"
)

OUTPUT_DIR = PROJECT_ROOT / "data/processed/rainfall"

OUTPUT_FILE = (
    OUTPUT_DIR /
    "turkana_subcounty_monthly_rainfall.csv"
)

EXPECTED_RECORDS = 540

# =====================================================
# LOAD BOUNDARIES
# =====================================================

print("=" * 65)
print("TURKANA SUB-COUNTY RAINFALL EXTRACTION")
print("=" * 65)

print("\nLoading Turkana sub-county boundaries...")

gdf = gpd.read_file(BOUNDARY_FILE)

if gdf.crs is None:
    raise ValueError("GeoJSON has no CRS defined.")

if gdf.crs.to_epsg() != 4326:
    gdf = gdf.to_crs("EPSG:4326")

if len(gdf) != 6:
    raise ValueError(
        f"Expected 6 sub-counties, found {len(gdf)}"
    )

if not gdf.geometry.is_valid.all():
    raise ValueError("Invalid sub-county geometries detected.")

if gdf.geometry.is_empty.any():
    raise ValueError("Empty geometries detected.")

print("Sub-counties loaded:", len(gdf))

# =====================================================
# IDENTIFY RASTER FILES
# =====================================================

raster_files = sorted(RASTER_DIR.glob("chirps-v3.0.*.tif"))

print("\nCHIRPS files found:", len(raster_files))

if len(raster_files) != EXPECTED_RECORDS:
    raise ValueError(
        f"Expected {EXPECTED_RECORDS} files, "
        f"found {len(raster_files)}"
    )

# Extract dates from filenames
date_pattern = re.compile(
    r"chirps-v3\.0\.(\d{4})\.(\d{2})\.tif$"
)

raster_dates = []

for file in raster_files:
    match = date_pattern.fullmatch(file.name)

    if not match:
        raise ValueError(
            f"Unexpected filename format: {file.name}"
        )

    year, month = map(int, match.groups())

    raster_dates.append(pd.Timestamp(year, month, 1))

# Verify complete monthly sequence
expected_dates = pd.date_range(
    start="1981-01-01",
    end="2025-12-01",
    freq="MS"
)

if list(raster_dates) != list(expected_dates):
    raise ValueError(
        "Missing, duplicated or incorrectly ordered months."
    )

print("Monthly sequence verified: 1981-01 to 2025-12")

# =====================================================
# RAINFALL EXTRACTION
# =====================================================

results = []

print("\nStarting spatial extraction...\n")

for index, raster_path in enumerate(raster_files, start=1):

    date = raster_dates[index - 1]

    print(
        f"\n[{index}/{EXPECTED_RECORDS}] "
        f"Processing {date.strftime('%Y-%m')}..."
    )

    with rasterio.open(raster_path) as src:

        if src.crs is None:
            raise ValueError(
                f"Raster has no CRS: {raster_path.name}"
            )

        if src.crs.to_epsg() != 4326:
            raise ValueError(
                f"Unexpected raster CRS: {src.crs}"
            )

        for _, row in gdf.iterrows():

            subcounty = row["adm2_name"]
            geometry = mapping(row.geometry)

            try:
                # Crop raster to the sub-county boundary
                clipped, transform = mask(
                    src,
                    [geometry],
                    crop=True,
                    filled=False,
                    all_touched=False
                )

                # Extract valid rainfall pixels
                values = np.asarray(
                    clipped[0].compressed(),
                    dtype=np.float64
                )

                values = values[np.isfinite(values)]

                if len(values) == 0:
                    raise ValueError(
                        f"No valid rainfall pixels for {subcounty}"
                    )

                # Calculate rainfall statistics
                results.append({
                    "date": date.strftime("%Y-%m-%d"),
                    "year": date.year,
                    "month": date.month,
                    "subcounty": subcounty,
                    "mean_rainfall_mm": float(np.mean(values)),
                    "median_rainfall_mm": float(np.median(values)),
                    "min_rainfall_mm": float(np.min(values)),
                    "max_rainfall_mm": float(np.max(values)),
                    "std_rainfall_mm": float(np.std(values)),
                    "valid_pixel_count": len(values)
                })

            except Exception as error:
                raise RuntimeError(
                    f"Extraction failed: {date:%Y-%m}, "
                    f"{subcounty}: {error}"
                ) from error

    print("  Completed six sub-counties.")

# =====================================================
# CREATE AND SAVE DATASET
# =====================================================

df = pd.DataFrame(results)

df = df.sort_values(
    ["date", "subcounty"]
).reset_index(drop=True)

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

df.to_csv(OUTPUT_FILE, index=False)

# =====================================================
# VALIDATION
# =====================================================

print("\n" + "=" * 65)
print("EXTRACTION RESULTS")
print("=" * 65)

print("Total records:", len(df))
print("Expected records:", EXPECTED_RECORDS * 6)

print("\nRecords per sub-county:")
print(df.groupby("subcounty").size())

print("\nMissing values:")
print(df.isnull().sum())

print("\nOverall rainfall statistics:")
print(df["mean_rainfall_mm"].describe())

print("\nDate coverage:")
print("Start:", df["date"].min())
print("End:", df["date"].max())

print("\nUnique months:", df["date"].nunique())
print("Unique sub-counties:", df["subcounty"].nunique())

if len(df) == 3240 and df["date"].nunique() == 540:
    print("\nSUCCESS: All 3,240 records extracted!")
else:
    print("\nWARNING: Extraction validation needs attention.")

print("\nSaved dataset:")
print(OUTPUT_FILE)

print("=" * 65)
