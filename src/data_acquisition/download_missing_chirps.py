
import requests
import rasterio
import time
import shutil

from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# ==================================================
# CONFIGURATION
# ==================================================

ROOT = Path(__file__).resolve().parents[2]

OUTPUT = ROOT / "DATA" / "raw" / "chirps"
STAGING = ROOT / "DATA" / "raw" / "chirps_usgs_staging"

OUTPUT.mkdir(parents=True, exist_ok=True)
STAGING.mkdir(parents=True, exist_ok=True)

BASE_URL = (
    "https://edcintl.cr.usgs.gov/downloads/sciweb1/"
    "shared/fews/web/global/monthly/chirps/final/"
    "downloads/monthly/"
)

missing = [
    (1995, 11), (1995, 12),
    *[(1996, m) for m in range(1, 13)],
    (1997, 1)
]

CHUNK_SIZE = 256 * 1024
MAX_ATTEMPTS = 20

# ==================================================
# SESSION
# ==================================================

session = requests.Session()

retry = Retry(
    total=5,
    connect=5,
    read=5,
    backoff_factor=2,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"]
)

session.mount(
    "https://",
    HTTPAdapter(max_retries=retry)
)

# ==================================================
# RESUMABLE DOWNLOAD
# ==================================================

def download_file(filename):

    url = BASE_URL + filename

    destination = STAGING / filename
    temporary = STAGING / (filename + ".part")

    for attempt in range(1, MAX_ATTEMPTS + 1):

        try:

            downloaded = (
                temporary.stat().st_size
                if temporary.exists()
                else 0
            )

            headers = {}

            if downloaded > 0:
                headers["Range"] = f"bytes={downloaded}-"

            print(
                f"\nAttempt {attempt}/{MAX_ATTEMPTS}"
                f" | {filename}"
                f" | Downloaded: {downloaded / 1024**2:.2f} MB"
            )

            with session.get(
                url,
                headers=headers,
                stream=True,
                timeout=(30, 120)
            ) as response:

                if downloaded > 0 and response.status_code == 206:

                    content_range = response.headers.get(
                        "Content-Range", ""
                    )

                    if not content_range.startswith(
                        f"bytes {downloaded}-"
                    ):
                        raise ValueError(
                            "Server returned an unexpected byte range"
                        )

                    mode = "ab"

                elif response.status_code == 200:

                    # Server ignored Range: restart safely.
                    downloaded = 0
                    mode = "wb"

                else:
                    response.raise_for_status()
                    raise ValueError("Unexpected HTTP response")

                total_size = response.headers.get("Content-Length")

                total_size = (
                    int(total_size) + downloaded
                    if total_size
                    else None
                )

                with open(temporary, mode) as file:

                    for chunk in response.iter_content(
                        chunk_size=CHUNK_SIZE
                    ):

                        if chunk:
                            file.write(chunk)

                current_size = temporary.stat().st_size

                if total_size and current_size != total_size:
                    raise ValueError(
                        f"Incomplete: {current_size}/{total_size} bytes"
                    )

            # TIFF signature check
            with open(temporary, "rb") as file:
                header = file.read(4)

            if header not in (b"II*\x00", b"MM\x00*"):
                raise ValueError("Invalid TIFF header")

            # Full raster validation
            with rasterio.open(temporary) as src:
                src.read(1, window=((0, 1), (0, 1)))

            temporary.replace(destination)

            print(f"SUCCESS: {filename}")

            return True

        except Exception as error:

            print(f"Interrupted: {error}")

            print("Waiting 5 seconds before retry...")

            time.sleep(5)

    print(f"FAILED AFTER ALL ATTEMPTS: {filename}")

    return False


# ==================================================
# DOWNLOAD ALL MISSING FILES
# ==================================================

successful = []
failed = []

for index, (year, month) in enumerate(missing, 1):

    filename = f"chirps-v3.0.{year}.{month:02d}.tif"

    print("\n" + "=" * 55)
    print(f"FILE {index}/15: {filename}")
    print("=" * 55)

    if download_file(filename):
        successful.append(filename)
    else:
        failed.append(filename)


# ==================================================
# RASTER GRID COMPATIBILITY
# ==================================================

if successful:

    references = list(OUTPUT.glob("chirps-v3.0.*.tif"))

    if not references:
        print("No reference raster available.")
    else:

        with rasterio.open(references[0]) as ref:

            reference_grid = (
                ref.crs,
                ref.width,
                ref.height,
                ref.transform
            )

        compatible = []

        for filename in successful:

            with rasterio.open(STAGING / filename) as src:

                grid = (
                    src.crs,
                    src.width,
                    src.height,
                    src.transform
                )

                if grid == reference_grid:
                    compatible.append(filename)
                else:
                    print(f"GRID MISMATCH: {filename}")

        if len(compatible) == len(successful):

            for filename in compatible:

                shutil.move(
                    str(STAGING / filename),
                    str(OUTPUT / filename)
                )

            print("\nAll downloaded files passed grid comparison.")

        else:
            print(
                "\nSome files have incompatible grids."
                "\nNothing was moved into the main dataset."
            )


# ==================================================
# FINAL SUMMARY
# ==================================================

print("\n" + "=" * 55)
print("DOWNLOAD SUMMARY")
print("=" * 55)

print("Successful:", len(successful))
print("Failed:", len(failed))

if failed:

    print("\nFiles still missing:")

    for filename in failed:
        print(filename)

print("\nProcess completed.")
