
from pathlib import Path
import geopandas as gpd
import rasterio

# Project paths
boundary_file = Path("data/geographic/turkana/turkana_subcounties.geojson")
raster_folder = Path("data/raw/chirps")

print("=" * 60)
print("TURKANA WEATHER INTELLIGENCE - INPUT INSPECTION")
print("=" * 60)

# 1. Inspect sub-county boundaries
print("\n1. SUB-COUNTY GEOJSON")

gdf = gpd.read_file(boundary_file)

print("CRS:", gdf.crs)
print("Number of features:", len(gdf))
print("Columns:", list(gdf.columns))
print("\nSub-county attributes:")
print(gdf.drop(columns="geometry").to_string(index=False))

print("\nGeometry validity:", gdf.geometry.is_valid.all())
print("Empty geometries:", gdf.geometry.is_empty.sum())

# 2. Inspect CHIRPS files
print("\n2. CHIRPS RASTERS")

files = sorted(raster_folder.glob("*.tif"))

print("Total TIFF files:", len(files))

if files:
    print("First file:", files[0].name)
    print("Last file:", files[-1].name)

    with rasterio.open(files[0]) as src:
        print("\nRaster CRS:", src.crs)
        print("Dimensions:", src.width, "x", src.height)
        print("Bands:", src.count)
        print("Resolution:", src.res)
        print("NoData:", src.nodata)
        print("Data type:", src.dtypes)

print("\nINSPECTION COMPLETE")
