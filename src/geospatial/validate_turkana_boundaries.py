
import geopandas as gpd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

DATA_DIR = BASE_DIR / "data" / "geographic" / "turkana"

county = gpd.read_file(DATA_DIR / "turkana_county.geojson")
subcounties = gpd.read_file(DATA_DIR / "turkana_subcounties.geojson")

print("TURKANA GEOGRAPHIC DATA VALIDATION")
print("----------------------------------")

print("County CRS:", county.crs)
print("Sub-counties CRS:", subcounties.crs)

print("\nGeometry validation:")
print("County geometry valid:", county.geometry.is_valid.all())
print("Sub-county geometries valid:", subcounties.geometry.is_valid.all())

print("\nMissing geometries:")
print("County:", county.geometry.is_empty.sum())
print("Sub-counties:", subcounties.geometry.is_empty.sum())

print("\nSub-county count:", len(subcounties))

print("\nSub-county areas (km²):")
areas = subcounties.to_crs(epsg=6933)
print(
    areas.assign(area_km2=areas.geometry.area / 1_000_000)
    [["adm2_name", "area_km2"]]
    .round(2)
    .to_string(index=False)
)

print("\nValidation complete.")
