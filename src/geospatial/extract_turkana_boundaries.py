
import geopandas as gpd
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parents[2]

BOUNDARY_DIR = BASE_DIR / "data" / "geographic" / "kenya_boundaries"
OUTPUT_DIR = BASE_DIR / "data" / "geographic" / "turkana"

OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Load county boundaries
counties = gpd.read_file(
    BOUNDARY_DIR / "ken_admin1.geojson"
)

# Extract Turkana County
turkana = counties[
    counties["adm1_pcode"] == "KE023"
].copy()

if turkana.empty:
    raise ValueError("Turkana County was not found.")

# Load administrative level 2 boundaries
subcounties = gpd.read_file(
    BOUNDARY_DIR / "ken_admin2.geojson"
)

# Extract Turkana sub-counties
turkana_subcounties = subcounties[
    subcounties["adm1_pcode"] == "KE023"
].copy()

if turkana_subcounties.empty:
    raise ValueError("No Turkana sub-counties found.")

# Save extracted boundaries
turkana.to_file(
    OUTPUT_DIR / "turkana_county.geojson",
    driver="GeoJSON"
)

turkana_subcounties.to_file(
    OUTPUT_DIR / "turkana_subcounties.geojson",
    driver="GeoJSON"
)

print("TURKANA BOUNDARY EXTRACTION COMPLETE")
print("-----------------------------------")

print("County:", turkana.iloc[0]["adm1_name"])
print("County code:", turkana.iloc[0]["adm1_pcode"])

print("\nSub-counties found:")
print(
    turkana_subcounties[
        ["adm2_name", "adm2_pcode"]
    ].to_string(index=False)
)

print("\nTotal sub-counties:", len(turkana_subcounties))

print("\nSaved files in:", OUTPUT_DIR)
