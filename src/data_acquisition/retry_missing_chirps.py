
import requests
import time
from pathlib import Path

# ==========================================
# CONFIGURATION
# ==========================================

folder = Path("data/raw/chirps")
folder.mkdir(parents=True, exist_ok=True)

base_url = (
    "https://edcintl.cr.usgs.gov/downloads/sciweb1/"
    "shared/fews/web/global/monthly/chirps/final/"
    "downloads/monthly/"
)

missing_files = [
    "chirps-v3.0.1995.12.tif",
    "chirps-v3.0.1996.02.tif",
    "chirps-v3.0.1996.03.tif",
]

MAX_RETRIES = 5

# ==========================================
# DOWNLOAD FUNCTION
# ==========================================

def download_file(filename):

    url = base_url + filename
    destination = folder / filename
    temp_file = folder / (filename + ".part")

    for attempt in range(1, MAX_RETRIES + 1):

        print(f"\nDownloading {filename}")
        print(f"Attempt {attempt}/{MAX_RETRIES}")

        try:
            if temp_file.exists():
                temp_file.unlink()

            with requests.get(
                url,
                stream=True,
                timeout=(30, 300)
            ) as response:

                response.raise_for_status()

                expected_size = int(
                    response.headers.get("Content-Length", 0)
                )

                downloaded_size = 0

                with open(temp_file, "wb") as file:

                    for chunk in response.iter_content(
                        chunk_size=1024 * 1024
                    ):

                        if chunk:
                            file.write(chunk)
                            downloaded_size += len(chunk)

                        print(
                            f"\rDownloaded: "
                            f"{downloaded_size / (1024*1024):.2f} MB",
                            end=""
                        )

            # Verify TIFF file
            with open(temp_file, "rb") as file:
                header = file.read(4)

            valid_tiff = header in (
                b"II*\x00",
                b"MM\x00*"
            )

            complete = (
                expected_size == 0
                or downloaded_size == expected_size
            )

            if not valid_tiff:
                raise ValueError("Invalid TIFF header")

            if not complete:
                raise ValueError("Incomplete download")

            # Save completed file
            temp_file.replace(destination)

            print(f"\nSUCCESS: {filename}")
            print(
                f"File size: "
                f"{downloaded_size / (1024*1024):.2f} MB"
            )

            return True

        except Exception as error:

            print(f"\nFAILED: {error}")

            if temp_file.exists():
                temp_file.unlink()

            if attempt < MAX_RETRIES:
                wait = attempt * 10
                print(f"Retrying in {wait} seconds...")
                time.sleep(wait)

    print(f"\nGAVE UP: {filename}")
    return False


# ==========================================
# MAIN EXECUTION
# ==========================================

print("=" * 50)
print("CHIRPS MISSING FILE RECOVERY")
print("=" * 50)

successful = 0

for filename in missing_files:

    if download_file(filename):
        successful += 1

print("\n" + "=" * 50)
print("DOWNLOAD SUMMARY")
print("=" * 50)

print(f"Successfully recovered: {successful}/3")
print(f"Failed: {3 - successful}/3")

# Count all TIFF files
all_files = list(folder.rglob("*.tif"))

print(f"\nTotal CHIRPS TIFF files: {len(all_files)}")
print("Expected: 540")

if len(all_files) == 540:
    print("SUCCESS: All 540 files are present!")
else:
    print(f"Still missing: {540 - len(all_files)} files")
