
from pathlib import Path
import rasterio

# CHIRPS data directory
DATA_DIR = Path("data/raw/chirps")

files = sorted(DATA_DIR.glob("*.tif"))

print("=" * 55)
print("CHIRPS RASTER INTEGRITY CHECK")
print("=" * 55)

print(f"\nTotal files found: {len(files)}")
print("Expected files: 540")

valid = 0
invalid = []

for i, file in enumerate(files, start=1):
    try:
        with rasterio.open(file) as src:
            # Check raster dimensions and readable data
            if src.width <= 0 or src.height <= 0:
                raise ValueError("Invalid raster dimensions")

            if src.count < 1:
                raise ValueError("No raster bands")

            # Read a small window to test actual data access
            src.read(1, window=((0, 10), (0, 10)))

        valid += 1
        print(f"[{i}/540] VALID: {file.name}")

    except Exception as e:
        invalid.append((file.name, str(e)))
        print(f"[{i}/540] INVALID: {file.name} - {e}")

print("\n" + "=" * 55)
print("FINAL RESULTS")
print("=" * 55)

print(f"Total files: {len(files)}")
print(f"Valid files: {valid}")
print(f"Invalid files: {len(invalid)}")

if len(files) == 540 and valid == 540:
    print("\nSUCCESS: All 540 rasters passed the integrity check!")
else:
    print("\nWARNING: Some files need attention.")

if invalid:
    print("\nFiles requiring investigation:")
    for name, error in invalid:
        print(f"{name}: {error}")
