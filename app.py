from pathlib import Path
from io import BytesIO

import geopandas as gpd
import pandas as pd

from flask import (
    Flask,
    jsonify,
    render_template,
    request,
    send_file,
)

from src.assistant.assistant_service import answer_rainfall_question
from reports.pdf_generator import generate_annual_trend_pdf


# ============================================================
# CONFIGURATION
# ============================================================

ROOT = Path(__file__).resolve().parent

HISTORICAL_DATA = (
    ROOT / "data" / "processed" / "rainfall"
    / "turkana_subcounty_monthly_rainfall_1981_2026.csv"
)

FORECAST_DATA = (
    ROOT / "models" / "rainfall" / "forecasts"
    / "turkana_subcounty_rainfall_forecast_dec2026_nov2027.csv"
)

BOUNDARIES_DATA = (
    ROOT / "data" / "geographic" / "turkana"
    / "turkana_subcounties.geojson"
)

COUNTY_BOUNDARY_DATA = (
    ROOT / "data" / "geographic" / "turkana"
    / "turkana_county.geojson"
)

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

app = Flask(
    __name__,
    template_folder="web/templates",
    static_folder="web/static",
)


# ============================================================
# LOAD DATA
# ============================================================

def load_csv(path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    df = pd.read_csv(path)
    df["date"] = pd.to_datetime(df["date"])

    return df


def load_boundaries(path):
    if not path.exists():
        raise FileNotFoundError(f"File not found: {path}")

    gdf = gpd.read_file(path)

    if gdf.crs is None:
        raise ValueError(f"Missing CRS in {path.name}")

    gdf = gdf.to_crs(epsg=4326)

    return gdf


historical_df = load_csv(HISTORICAL_DATA)
forecast_df = load_csv(FORECAST_DATA)

subcounty_gdf = load_boundaries(BOUNDARIES_DATA)
county_gdf = load_boundaries(COUNTY_BOUNDARY_DATA)


# ============================================================
# BASIC DATA VALIDATION
# ============================================================

if historical_df.empty or forecast_df.empty:
    raise ValueError("Historical or forecast dataset is empty.")

if historical_df["subcounty"].nunique() != 6:
    raise ValueError("Expected six historical sub-counties.")

if forecast_df["subcounty"].nunique() != 6:
    raise ValueError("Expected six forecast sub-counties.")

if historical_df["mean_rainfall_mm"].isna().any():
    raise ValueError("Historical rainfall contains missing values.")

if forecast_df["predicted_rainfall_mm"].isna().any():
    raise ValueError("Forecast rainfall contains missing values.")

print("Turkana Weather Intelligence data loaded successfully.")
print(f"Historical records: {len(historical_df)}")
print(f"Forecast records: {len(forecast_df)}")
print(f"Sub-county boundaries: {len(subcounty_gdf)}")


# ============================================================
# REPORT HELPERS
# ============================================================

def prepare_historical_data():
    """
    Return a copy of historical data with year and month columns.
    """
    data = historical_df.copy()

    if "year" not in data.columns:
        data["year"] = data["date"].dt.year

    if "month" not in data.columns:
        data["month"] = data["date"].dt.month

    return data


def csv_download(data, filename):
    """
    Convert a DataFrame into a downloadable CSV response.
    """
    csv_bytes = data.to_csv(
        index=False
    ).encode("utf-8-sig")

    buffer = BytesIO(csv_bytes)
    buffer.seek(0)

    return send_file(
        buffer,
        mimetype="text/csv",
        as_attachment=True,
        download_name=filename,
    )


def get_complete_annual_totals(data):
    """
    Calculate annual totals using complete years only.

    A complete year must contain exactly 12 monthly records.
    """
    annual = (
        data.groupby(["subcounty", "year"])
        .agg(
            annual_total_of_monthly_spatial_means_mm=(
                "mean_rainfall_mm", "sum"
            ),
            months_included=("month", "nunique"),
            records_included=("month", "size"),
        )
        .reset_index()
    )

    annual = annual[
        (annual["months_included"] == 12)
        & (annual["records_included"] == 12)
    ].copy()

    annual = annual.drop(
        columns=["records_included"]
    )

    annual = annual.sort_values(
        ["subcounty", "year"]
    )

    annual[
        "annual_total_of_monthly_spatial_means_mm"
    ] = annual[
        "annual_total_of_monthly_spatial_means_mm"
    ].round(2)

    return annual


# ============================================================
# HOME PAGE
# ============================================================

@app.route("/")
def home():
    return render_template("index.html")


# ============================================================
# API: PROJECT STATUS
# ============================================================

@app.route("/api/status")
def status():

    return jsonify({
        "project": "Turkana Weather Intelligence",
        "status": "operational",
        "historical_records": len(historical_df),
        "forecast_records": len(forecast_df),
        "historical_start": historical_df["date"].min().strftime("%Y-%m"),
        "historical_end": historical_df["date"].max().strftime("%Y-%m"),
        "forecast_start": forecast_df["date"].min().strftime("%Y-%m"),
        "forecast_end": forecast_df["date"].max().strftime("%Y-%m"),
        "subcounties": SUBCOUNTIES,
    })


# ============================================================
# API: HISTORICAL RAINFALL
# ============================================================

@app.route("/api/rainfall/historical")
def historical_rainfall():

    data = historical_df.copy()

    subcounty = request.args.get("subcounty")
    year = request.args.get("year", type=int)

    if subcounty:
        if subcounty not in SUBCOUNTIES:
            return jsonify({"error": "Unknown sub-county"}), 400

        data = data[data["subcounty"] == subcounty]

    if year:
        data = data[data["year"] == year]

    records = data.sort_values(
        ["date", "subcounty"]
    ).copy()

    records["date"] = records["date"].dt.strftime("%Y-%m-%d")

    return jsonify(records.to_dict(orient="records"))


# ============================================================
# API: RAINFALL FORECAST
# ============================================================

@app.route("/api/rainfall/forecast")
def rainfall_forecast():

    data = forecast_df.copy()

    subcounty = request.args.get("subcounty")

    if subcounty:
        if subcounty not in SUBCOUNTIES:
            return jsonify({"error": "Unknown sub-county"}), 400

        data = data[data["subcounty"] == subcounty]

    data = data.sort_values(
        ["date", "subcounty"]
    ).copy()

    data["date"] = data["date"].dt.strftime("%Y-%m-%d")

    return jsonify({
        "forecast_method": "Seasonal Climatology",
        "historical_data_cutoff": "2026-10",
        "records": data.to_dict(orient="records"),
    })


# ============================================================
# API: SUB-COUNTY SUMMARY
# ============================================================

@app.route("/api/rainfall/summary")
def rainfall_summary():

    summary = (
        historical_df.groupby("subcounty")
        ["mean_rainfall_mm"]
        .agg(
            average_monthly_rainfall_mm="mean",
            minimum_rainfall_mm="min",
            maximum_rainfall_mm="max",
        )
        .reset_index()
    )

    summary = summary.round(2)

    return jsonify(summary.to_dict(orient="records"))


# ============================================================
# API: SUB-COUNTY GEOJSON
# ============================================================

@app.route("/api/boundaries/subcounties")
def subcounty_boundaries():

    return jsonify(
        subcounty_gdf.__geo_interface__
    )


# ============================================================
# API: COUNTY GEOJSON
# ============================================================

@app.route("/api/boundaries/county")
def county_boundary():

    return jsonify(
        county_gdf.__geo_interface__
    )


# ============================================================
# CSV REPORT 1: HISTORICAL MONTHLY RAINFALL
# ============================================================

@app.route("/api/reports/historical.csv")
def download_historical_report():

    data = prepare_historical_data()

    subcounty = request.args.get("subcounty")
    year = request.args.get("year", type=int)

    if subcounty:
        if subcounty not in SUBCOUNTIES:
            return jsonify({"error": "Unknown sub-county"}), 400

        data = data[data["subcounty"] == subcounty]

    if year:
        data = data[data["year"] == year]

    if data.empty:
        return jsonify({
            "error": "No historical records match the selected filters."
        }), 404

    data = data.sort_values(
        ["date", "subcounty"]
    ).copy()

    data["date"] = data["date"].dt.strftime("%Y-%m-%d")

    filename_parts = ["turkana_historical_rainfall"]

    if subcounty:
        filename_parts.append(
            subcounty.lower().replace(" ", "_")
        )

    if year:
        filename_parts.append(str(year))

    filename = "_".join(filename_parts) + ".csv"

    return csv_download(data, filename)


# ============================================================
# CSV REPORT 2: ANNUAL TREND FOR ONE SUB-COUNTY
# ============================================================

@app.route("/api/reports/annual-trend.csv")
def download_annual_trend_report():

    subcounty = request.args.get("subcounty")

    if not subcounty:
        return jsonify({
            "error": "Please provide a sub-county."
        }), 400

    if subcounty not in SUBCOUNTIES:
        return jsonify({
            "error": "Unknown sub-county."
        }), 400

    data = prepare_historical_data()

    data = data[
        data["subcounty"] == subcounty
    ].copy()

    annual = get_complete_annual_totals(data)

    if annual.empty:
        return jsonify({
            "error": "No complete annual records are available."
        }), 404

    annual = annual[
        annual["subcounty"] == subcounty
    ].copy()

    annual["calculation_note"] = (
        "Sum of 12 monthly spatial mean rainfall estimates; "
        "not a direct gauge measurement or an areal county total."
    )

    filename = (
        f"turkana_{subcounty.lower().replace(' ', '_')}"
        "_annual_rainfall_trend.csv"
    )

    return csv_download(annual, filename)


# ============================================================
# CSV REPORT 3: ANNUAL COMPARISON ACROSS ALL SUB-COUNTIES
# ============================================================

@app.route("/api/reports/annual-comparison.csv")
def download_annual_comparison_report():

    year = request.args.get("year", type=int)

    if not year:
        return jsonify({
            "error": "Please provide a year, for example ?year=2025."
        }), 400

    data = prepare_historical_data()

    data = data[
        data["year"] == year
    ].copy()

    if data.empty:
        return jsonify({
            "error": f"No historical records are available for {year}."
        }), 404

    annual = get_complete_annual_totals(data)

    available_subcounties = set(annual["subcounty"].tolist())

    if available_subcounties != set(SUBCOUNTIES):
        return jsonify({
            "error": (
                f"A complete annual comparison is not available "
                f"for all six sub-counties in {year}."
            )
        }), 400

    annual = annual[
        annual["year"] == year
    ].copy()

    annual = annual.sort_values(
        "annual_total_of_monthly_spatial_means_mm",
        ascending=False,
    )

    annual["rank"] = range(1, len(annual) + 1)

    annual["calculation_note"] = (
        "Sum of 12 monthly spatial mean rainfall estimates; "
        "not a direct gauge measurement or an areal county total."
    )

    filename = f"turkana_annual_rainfall_comparison_{year}.csv"

    return csv_download(annual, filename)


# ============================================================
# PDF REPORT: ANNUAL TREND FOR ONE SUB-COUNTY
# ============================================================

@app.route("/api/reports/annual-trend.pdf")
def download_annual_trend_pdf():

    subcounty = request.args.get("subcounty", "").strip()

    if not subcounty:
        return jsonify({
            "error": "Please provide a sub-county."
        }), 400

    if subcounty not in SUBCOUNTIES:
        return jsonify({
            "error": "Unknown sub-county."
        }), 400

    try:
        data = prepare_historical_data()

        pdf_buffer = generate_annual_trend_pdf(
            data,
            subcounty
        )

        filename = (
            f"turkana_{subcounty.lower().replace(' ', '_')}"
            "_annual_rainfall_report.pdf"
        )

        return send_file(
            pdf_buffer,
            mimetype="application/pdf",
            as_attachment=True,
            download_name=filename
        )

    except ValueError as error:
        return jsonify({
            "error": str(error)
        }), 400

    except Exception:
        app.logger.exception("PDF report generation failed.")

        return jsonify({
            "error": "Unable to generate the PDF report."
        }), 500


# ============================================================
# API: CLIMATE ASSISTANT
# ============================================================

@app.route("/api/assistant/chat", methods=["POST"])
def climate_assistant():

    try:
        payload = request.get_json(silent=True)

        if not isinstance(payload, dict):
            return jsonify({
                "error": "Invalid request. Please submit a JSON question."
            }), 400

        question = payload.get("question")

        if not isinstance(question, str) or not question.strip():
            return jsonify({
                "error": "Please enter a question."
            }), 400

        if len(question) > 1000:
            return jsonify({
                "error": (
                    "Your question is too long. "
                    "Please keep it under 1000 characters."
                )
            }), 400

        result = answer_rainfall_question(question.strip())

        return jsonify({
            "answer": result.get("answer", ""),
            "source": result.get("source"),
            "data": result.get("data"),
        })

    except Exception:
        app.logger.exception("Climate Assistant request failed.")

        return jsonify({
            "error": (
                "The Climate Assistant encountered an internal error. "
                "Please try again."
            )
        }), 500


# ============================================================
# RUN APPLICATION
# ============================================================

if __name__ == "__main__":

    app.run(
        host="127.0.0.1",
        port=5000,
        debug=True,
    )