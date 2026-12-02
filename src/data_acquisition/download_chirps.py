
import requests
import time
from pathlib import Path
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

# --------------------------------------------------
# CONFIGURATION
# --------------------------------------------------

UCSB_BASE_URL = (
    "https://data.chc.ucsb.edu/products/CHIRPS/v3.0/"
    "monthly/africa/tifs/"
)

AWS_BASE_URL = (
    "https://digital-atlas.s3.amazonaws.com/"
    "domain=climate/type=observational/"
    "source=chirps-chirts-era5/region=africa/"
    "processing=monthly/variable=PTOT/"
)

PROJECT_DIR = Path(__file__).resolve().parents[2]

OUTPUT_DIR = PROJECT_DIR / "data" / "raw" / "chirps"
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

START_YEAR = 1981
END_YEAR = 2025

# --------------------------------------------------
# SESSION AND RETRY CONFIGURATION
# --------------------------------------------------

session = requests.Session()

retry_strategy = Retry(
    total=3,
    connect=3,
    read=3,
    backoff_factor=2,
    status_forcelist=[429, 500, 502, 503, 504],
    allowed_methods=["GET"],
)

adapter = HTTPAdapter(
    max_retries=retry_strategy,
    pool_connections=5,
    pool_maxsize=5,
)

session.mount("https://", adapter)
session.mount("http://", adapter)

session.headers.update({
    "User-Agent": "Turkana-Weather-Intelligence/1.0"
})

# --------------------------------------------------
# TIFF VALIDATION
# --------------------------------------------------

def is_valid_tiff(file_path):

    if not file_path.exists():
        return False

    if file_path.stat().st_size < 1000:
        return False

    try:
        with open(file_path, "rb") as file:
            header = file.read(4)

        return header in (
            b"II*\x00",
            b"MM\x00*",
            b"II+\x00",
            b"MM\x00+",
        )

    except Exception:
        return False


# --------------------------------------------------
# DOWNLOAD FUNCTION
# --------------------------------------------------

def download_file(url, output_path):

    temp_path = output_path.with_suffix(".tif.part")

    try:

        response = session.get(
            url,
            stream=True,
            timeout=(45, 180),
        )

        response.raise_for_status()

        with open(temp_path, "wb") as file:

            for chunk in response.iter_content(
                chunk_size=1024 * 1024
            ):

                if chunk:
                    file.write(chunk)

        response.close()

        if not is_valid_tiff(temp_path):

            raise ValueError(
                "Downloaded file is not a valid TIFF"
            )

        temp_path.replace(output_path)

        return True, None

    except Exception as error:

        if temp_path.exists():
            temp_path.unlink()

        return False, str(error)


# --------------------------------------------------
# DOWNLOAD WITH AUTOMATIC FALLBACK
# --------------------------------------------------

def download_chirps(year, month, output_path):

    original_filename = (
        f"chirps-v3.0.{year}.{month:02d}.tif"
    )

    aws_filename = (
        f"PTOT-{year}-{month:02d}.tif"
    )

    sources = [
        (
            "UCSB",
            UCSB_BASE_URL + original_filename
        ),
        (
            "AWS MIRROR",
            AWS_BASE_URL + aws_filename
        ),
    ]

    errors = []

    for source_name, url in sources:

        print(f"Trying {source_name}...")

        success, error = download_file(
            url,
            output_path
        )

        if success:

            return True, source_name

        errors.append(
            f"{source_name}: {error}"
        )

        print(
            f"[SOURCE FAILED] {source_name}: {error}"
        )

    return False, " | ".join(errors)


# --------------------------------------------------
# MAIN DOWNLOAD PROCESS
# --------------------------------------------------

def main():

    total = (END_YEAR - START_YEAR + 1) * 12

    completed = 0
    skipped = 0
    failed = []

    ucsb_downloads = 0
    aws_downloads = 0

    print("\nCHIRPS V3 MONTHLY RAINFALL DOWNLOAD")
    print("=" * 50)

    print(f"Period: {START_YEAR} - {END_YEAR}")
    print(f"Expected files: {total}")
    print(f"Output directory: {OUTPUT_DIR}")

    print("=" * 50)

    for year in range(START_YEAR, END_YEAR + 1):

        print(f"\nYEAR: {year}")
        print("-" * 35)

        for month in range(1, 13):

            filename = (
                f"chirps-v3.0.{year}.{month:02d}.tif"
            )

            output_path = OUTPUT_DIR / filename

            # --------------------------------------
            # SKIP VALID EXISTING FILES
            # --------------------------------------

            if is_valid_tiff(output_path):

                skipped += 1
                completed += 1

                print(f"[SKIPPED] {filename}")''

                continue

            # Remove invalid existing files
            if output_path.exists():
                output_path.unlink()

            # --------------------------------------
            # DOWNLOAD
            # --------------------------------------

            success, source = download_chirps(
                year,
                month,
                output_path
            )

            if success:

                completed += 1

                if source == "UCSB":
                    ucsb_downloads += 1

                elif source == "AWS MIRROR":
                    aws_downloads += 1

                print(
                    f"[{completed}/{total}] "
                    f"[SUCCESS - {source}] {filename}"
                )

            else:

                failed.append(filename)

                print(f"[FAILED] {filename}")
                print(f"Reason: {source}")

            time.sleep(1)

    # --------------------------------------------------
    # SAVE FAILED DOWNLOADS
    # --------------------------------------------------

    failed_file = OUTPUT_DIR / "failed_downloads.txt"

    if failed:

        with open(
            failed_file,
            "w",
            encoding="utf-8"
        ) as file:

            file.write("\n".join(failed))

    else:

        if failed_file.exists():
            failed_file.unlink()

    # --------------------------------------------------
    # FINAL SUMMARY
    # --------------------------------------------------

    print("\n")
    print("=" * 50)
    print("DOWNLOAD SUMMARY")
    print("=" * 50)

    print(f"Expected files: {total}")
    print(f"Completed: {completed}")
    print(f"Already existing: {skipped}")
    print(f"Downloaded from UCSB: {ucsb_downloads}")
    print(f"Downloaded from AWS: {aws_downloads}")
    print(f"Failed: {len(failed)}")

    if failed:

        print("\nFailed files:")

        for filename in failed:
            print(filename)

        print(
            f"\nFailed list: {failed_file}"
        )

    else:

        print("\nAll monthly files downloaded successfully!")

    print("=" * 50)


# --------------------------------------------------
# ENTRY POINT
# --------------------------------------------------

if __name__ == "__main__":
    main()
