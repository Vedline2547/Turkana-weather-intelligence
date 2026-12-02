
from pathlib import Path
import json

import numpy as np
import pandas as pd
import rasterio
from rasterio.mask import mask

ROOT = Path(__file__).resolve().parents[2]

NEW_DIR = ROOT / "data" / "raw" / "chirps_2026"
HIST_DIR = ROOT / "data" / "raw" / "chirps"

GEOJSON = (
    ROOT / "data" / "geographic" / "turkana"
    / "turkana_subcounties.geojson"
)

OUTPUT = (
    ROOT / "models" / "rainfall"
    / "chirps_2026_turkana_validation.csv"
)

# Load sub-county boundaries
with open(GEOJSON, "r", encoding="utf-8") as f:
    geojson = json.load(f)

features = geojson["features"]

# Find a historical raster for grid comparison
historical_files = sorted(HIST_DIR.glob("*.tif"))

if not historical_files:
    raise FileNotFoundError("No historical CHIRPS rasters found.")

results = []

with rasterio.open(historical_files[0]) as hist:

    hist_transform = hist.transform

    print("\nHISTORICAL GRID")
    print("Resolution:", hist_transform.a, hist_transform.e)
    print("Origin:", hist_transform.c, hist_transform.f)

    for month in range(1, 11):

        filename = f"chirps-v3.0.2026.{month:02d}.tif"
        path = NEW_DIR / filename

        if not path.exists():
            raise FileNotFoundError(path)

        with rasterio.open(path) as src:

            transform = src.transform

            x_offset = (
                hist_transform.c - transform.c
            ) / transform.a

            y_offset = (
                transform.f - hist_transform.f
            ) / abs(transform.e)

            aligned = (
                np.isclose(transform.a, hist_transform.a)
                and np.isclose(transform.e, hist_transform.e)
                and np.isclose(x_offset, round(x_offset))
                and np.isclose(y_offset, round(y_offset))
                and src.crs == hist.crs
            )

            print(f"\n{filename}")
            print("Grid aligned with historical:", aligned)
            print("Pixel size:", transform.a, transform.e)
            print("Scale:", src.scales)
            print("Offset:", src.offsets)

            for feature in features:

                properties = feature["properties"]
                name = properties["adm2_name"]
                geometry = feature["geometry"]

                try:
                    extracted, _ = mask(
                        src,
                        [geometry],
                        crop=True,
                        filled=False
                    )

                    values = extracted[0].compressed()

                    # The new files use -9999 as a missing-data sentinel.
                    values = values[
                        np.isfinite(values) & (values > -9990)
                    ]

                    if len(values) == 0:
                        raise ValueError("No valid pixels in boundary.")

                    record = {
                        "date": f"2026-{month:02d}-01",
                        "subcounty": name,
                        "mean_rainfall_mm": float(np.mean(values)),
                        "median_rainfall_mm": float(np.median(values)),
                        "min_rainfall_mm": float(np.min(values)),
                        "max_rainfall_mm": float(np.max(values)),
                        "valid_pixel_count": len(values),
                        "grid_aligned": aligned,
                    }

                    results.append(record)

                    print(
                        f"  {name}: "
                        f"mean={record['mean_rainfall_mm']:.2f} mm, "
                        f"pixels={len(values)}"
                    )

                except Exception as error:
                    raise RuntimeError(
                        f"Failed for {name}, {filename}: {error}"
                    ) from error

df = pd.DataFrame(results)

OUTPUT.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(OUTPUT, index=False)

print("\n" + "=" * 65)
print("TURKANA VALIDATION SUMMARY")
print("=" * 65)

print("Rows:", len(df))
print("Months:", df["date"].nunique())
print("Sub-counties:", df["subcounty"].nunique())
print("Missing values:", df.isna().sum().sum())
print("All grids aligned:", df["grid_aligned"].all())

print("\nMonthly rainfall by sub-county:")
print(
    df.pivot(
        index="subcounty",
        columns="date",
        values="mean_rainfall_mm"
    ).round(2).to_string()
)

if len(df) != 60:
    raise RuntimeError("Expected 60 records: 10 months x 6 sub-counties.")

if not df["grid_aligned"].all():
    raise RuntimeError("New rasters are not aligned with historical grid.")

if df["mean_rainfall_mm"].isna().any():
    raise RuntimeError("Missing rainfall averages detected.")

print("\nSaved:", OUTPUT)
