
import re
import calendar

from .rainfall_tools import (
    get_historical_rainfall,
    get_forecast_rainfall,
    compare_subcounty_rainfall,
    get_annual_subcounty_rainfall,
    get_monthly_rainfall_climatology,
    get_subcounty_annual_trend,
)
from .ollama_client import generate_answer


# ============================================================
# CONFIGURATION
# ============================================================

SUBCOUNTIES = [
    "Loima",
    "Turkana Central",
    "Turkana East",
    "Turkana North",
    "Turkana South",
    "Turkana West",
]

MONTHS = {
    name.lower(): number
    for number, name in enumerate(calendar.month_name)
    if name
}

MONTHS.update({
    name.lower(): number
    for number, name in enumerate(calendar.month_abbr)
    if name
})


SYSTEM_PROMPT = """
You are the Turkana Climate Assistant.

You explain rainfall and climate information to pastoralists,
local communities, county officers and climate professionals.

ACCURACY RULES:

1. Never invent rainfall figures, statistics, dates or data sources.
2. Never introduce numerical rainfall ranges unless supplied
   in verified information.
3. Historical rainfall statistics are CHIRPS-based spatial estimates.
4. Historical monthly minimum and maximum values are spatial
   statistics, NOT daily rainfall measurements.
5. Seasonal Climatology uses historical rainfall patterns for
   the corresponding calendar month.
6. Forecasts are estimates, not guarantees.
7. Clearly distinguish historical records from forecasts.
8. Never claim current knowledge of pasture, water availability,
   livestock conditions, security or migration routes without data.
9. Do not make unsupported drought declarations.
10. Explain concepts in simple, accessible language.
"""


# ============================================================
# QUESTION EXTRACTION
# ============================================================

def extract_question_details(question):
    question_lower = question.lower()

    subcounty = next(
        (
            name for name in SUBCOUNTIES
            if name.lower() in question_lower
        ),
        None
    )

    month = None

    for month_name, month_number in MONTHS.items():
        if re.search(
            rf"\b{re.escape(month_name)}\b",
            question_lower
        ):
            month = month_number
            break

    year_match = re.search(r"\b(19|20)\d{2}\b", question)

    year = int(year_match.group()) if year_match else None

    forecast_requested = any(
        word in question_lower
        for word in [
            "forecast",
            "predicted",
            "prediction",
            "expected",
        ]
    )

    return subcounty, year, month, forecast_requested


# ============================================================
# GENERAL CLIMATE QUESTIONS
# ============================================================

def answer_general_question(question):
    question_lower = question.lower()

    if "seasonal climatology" in question_lower:
        return {
            "answer": (
                "Seasonal climatology estimates typical weather "
                "conditions using historical climate records.\n\n"
                "In this project, historical rainfall for the "
                "corresponding calendar month in each sub-county "
                "is used to estimate rainfall for a future month.\n\n"
                "For example, an April estimate uses historical "
                "April rainfall records. It describes a typical "
                "historical pattern, not guaranteed future rainfall."
            ),
            "source": "Project forecasting methodology",
        }

    if (
        "difference" in question_lower
        and ("historical" in question_lower or "forecast" in question_lower)
    ):
        return {
            "answer": (
                "Historical rainfall describes estimates for months "
                "that have already occurred. Forecast rainfall estimates "
                "what may happen in a future month.\n\n"
                "This project uses CHIRPS-based historical rainfall "
                "data and Seasonal Climatology for future estimates.\n\n"
                "Forecasts are estimates, not guarantees."
            ),
            "source": "Project datasets and forecasting methodology",
        }

    climate_keywords = [
        "rainfall", "rain", "climate", "weather", "seasonal",
        "climatology", "forecast", "drought", "pastoralist",
        "pastoral", "livestock", "pasture", "water", "turkana",
        "precipitation", "humidity", "temperature", "wind",
        "solar radiation",
    ]

    if not any(word in question_lower for word in climate_keywords):
        return {
            "answer": (
                "I can help with rainfall information, historical "
                "patterns, forecasts and climate topics relevant "
                "to Turkana County."
            ),
            "source": None,
        }

    prompt = f"""
Answer this general climate education question:

{question}

Do not invent rainfall measurements, numerical ranges,
seasonal classifications or current weather conditions.

Explain the concept simply and concisely.
"""

    explanation = generate_answer(
        prompt,
        system=SYSTEM_PROMPT
    )

    return {
        "answer": explanation,
        "source": "General climate knowledge",
    }


# ============================================================
# MONTHLY SUB-COUNTY COMPARISON
# ============================================================

def answer_comparison_question(year, month):
    results = compare_subcounty_rainfall(year, month)

    if results is None:
        return {
            "answer": (
                f"Complete comparison data is unavailable for "
                f"{calendar.month_name[month]} {year}."
            ),
            "source": None,
        }

    highest = results[0]
    lowest = results[-1]

    lines = [
        f"Historical rainfall comparison for "
        f"{calendar.month_name[month]} {year}:",
        "",
    ]

    for index, item in enumerate(results, start=1):
        lines.append(
            f"{index}. {item['subcounty']}: "
            f"{item['mean_rainfall_mm']:.2f} mm"
        )

    lines.extend([
        "",
        f"Highest mean rainfall: {highest['subcounty']} "
        f"({highest['mean_rainfall_mm']:.2f} mm).",
        f"Lowest mean rainfall: {lowest['subcounty']} "
        f"({lowest['mean_rainfall_mm']:.2f} mm).",
        "",
        "These are historical monthly spatial mean rainfall estimates.",
    ])

    return {
        "answer": "\n".join(lines),
        "source": "Turkana historical sub-county rainfall dataset",
        "data": results,
    }


# ============================================================
# ANNUAL SUB-COUNTY COMPARISON
# ============================================================

def answer_annual_comparison(year):
    results = get_annual_subcounty_rainfall(year)

    if results is None:
        return {
            "answer": (
                f"Complete annual rainfall comparison data "
                f"is unavailable for {year}."
            ),
            "source": None,
        }

    lines = [
        f"Annual rainfall estimates across Turkana County in {year}:",
        "",
    ]

    for index, item in enumerate(results, start=1):
        lines.append(
            f"{index}. {item['subcounty']}: "
            f"{item['annual_rainfall_mm']:.2f} mm"
        )

    lines.extend([
        "",
        f"Highest: {results[0]['subcounty']} "
        f"({results[0]['annual_rainfall_mm']:.2f} mm).",
        f"Lowest: {results[-1]['subcounty']} "
        f"({results[-1]['annual_rainfall_mm']:.2f} mm).",
        "",
        "Annual totals are calculated by summing monthly "
        "spatial mean rainfall estimates.",
    ])

    return {
        "answer": "\n".join(lines),
        "source": "Turkana historical sub-county rainfall dataset",
        "data": results,
    }


# ============================================================
# MONTHLY CLIMATOLOGY
# ============================================================

def answer_monthly_climatology(subcounty=None):
    results = get_monthly_rainfall_climatology(subcounty)

    if results is None:
        return {
            "answer": "No monthly climatology data is available.",
            "source": None,
        }

    wettest = results[0]
    driest = results[-1]

    lines = [
        (
            f"Historical monthly rainfall patterns for {subcounty}:"
            if subcounty
            else "Historical monthly rainfall patterns across Turkana:"
        ),
        "",
    ]

    for item in results:
        lines.append(
            f"{calendar.month_name[item['month']]}: "
            f"{item['mean_rainfall_mm']:.2f} mm"
        )

    lines.extend([
        "",
        f"Highest average month: "
        f"{calendar.month_name[wettest['month']]} "
        f"({wettest['mean_rainfall_mm']:.2f} mm).",
        f"Lowest average month: "
        f"{calendar.month_name[driest['month']]} "
        f"({driest['mean_rainfall_mm']:.2f} mm).",
        "",
        "These figures are historical averages of monthly "
        "spatial mean rainfall estimates.",
    ])

    return {
        "answer": "\n".join(lines),
        "source": "Turkana historical rainfall dataset",
        "data": results,
    }


# ============================================================
# ANNUAL SUB-COUNTY TREND
# ============================================================

def answer_subcounty_trend(subcounty):
    results = get_subcounty_annual_trend(subcounty)

    if results is None:
        return {
            "answer": (
                f"Complete annual rainfall trend data is unavailable "
                f"for {subcounty}."
            ),
            "source": None,
        }

    lines = [
        f"Historical annual rainfall trend for {subcounty}:",
        "",
    ]

    for item in results:
        lines.append(
            f"{item['year']}: "
            f"{item['total_rainfall_mm']:.2f} mm"
        )

    wettest = max(
        results,
        key=lambda item: item["total_rainfall_mm"]
    )

    driest = min(
        results,
        key=lambda item: item["total_rainfall_mm"]
    )

    lines.extend([
        "",
        f"Wettest year in the available complete records: "
        f"{wettest['year']} "
        f"({wettest['total_rainfall_mm']:.2f} mm).",
        f"Driest year in the available complete records: "
        f"{driest['year']} "
        f"({driest['total_rainfall_mm']:.2f} mm).",
        "",
        "Annual totals are derived from monthly spatial mean "
        "rainfall estimates.",
    ])

    return {
        "answer": "\n".join(lines),
        "source": "Turkana historical sub-county rainfall dataset",
        "data": results,
    }


# ============================================================
# MAIN QUESTION HANDLER
# ============================================================

def answer_rainfall_question(question):

    if not isinstance(question, str) or not question.strip():
        return {
            "answer": "Please enter a question.",
            "source": None,
        }

    question = question.strip()
    question_lower = question.lower()

    subcounty, year, month, forecast_requested = (
        extract_question_details(question)
    )

    # --------------------------------------------------------
    # MONTHLY COMPARISON
    # --------------------------------------------------------

    comparison_keywords = [
        "compare",
        "comparison",
        "highest",
        "lowest",
        "wettest",
        "driest",
        "across all",
        "which sub-county",
        "which subcounty",
    ]

    is_comparison = any(
        word in question_lower
        for word in comparison_keywords
    )

    if (
        is_comparison
        and year
        and month
        and not subcounty
    ):
        if forecast_requested:
            return {
                "answer": (
                    "Historical comparisons are currently supported. "
                    "Forecast comparisons have not yet been implemented."
                ),
                "source": None,
            }

        return answer_comparison_question(year, month)

    # --------------------------------------------------------
    # ANNUAL COMPARISON
    # --------------------------------------------------------

    annual_keywords = [
        "annual rainfall",
        "yearly rainfall",
        "annual comparison",
        "compare annual",
    ]

    if (
        year
        and any(word in question_lower for word in annual_keywords)
    ):
        if subcounty:
            return answer_subcounty_trend(subcounty)

        return answer_annual_comparison(year)

    # --------------------------------------------------------
    # MONTHLY CLIMATOLOGY
    # --------------------------------------------------------

    climatology_keywords = [
        "wettest month",
        "driest month",
        "monthly average",
        "monthly averages",
        "rainfall pattern by month",
        "average rainfall by month",
    ]

    if any(word in question_lower for word in climatology_keywords):
        return answer_monthly_climatology(subcounty)

    # --------------------------------------------------------
    # ANNUAL TREND
    # --------------------------------------------------------

    trend_keywords = [
        "rainfall trend",
        "annual trend",
        "over the years",
        "year by year",
        "historical trend",
    ]

    if subcounty and any(
        word in question_lower for word in trend_keywords
    ):
        return answer_subcounty_trend(subcounty)

    # --------------------------------------------------------
    # HISTORICAL OR FORECAST LOOKUP
    # --------------------------------------------------------

    if year and month and not subcounty:
        return {
            "answer": (
                "Which Turkana sub-county are you asking about? "
                "Please specify Loima, Turkana Central, Turkana East, "
                "Turkana North, Turkana South or Turkana West."
            ),
            "source": None,
        }

    if not subcounty or not year or not month:
        return answer_general_question(question)

    is_future = (year, month) > (2026, 10)
    use_forecast = forecast_requested or is_future

    month_name = calendar.month_name[month]

    if use_forecast:
        data = get_forecast_rainfall(
            subcounty,
            year,
            month
        )

        if data is None:
            return {
                "answer": (
                    f"No forecast record is available for "
                    f"{subcounty} in {month_name} {year}."
                ),
                "source": None,
            }

        rainfall = data["predicted_rainfall_mm"]

        answer = (
            f"Rainfall forecast for {subcounty}, "
            f"{month_name} {year}: {rainfall:.2f} mm.\n\n"
            f"Forecast method: {data['forecast_method']}.\n"
            f"Historical data cutoff: "
            f"{data['historical_data_cutoff']}.\n\n"
            "This is an estimate, not a guarantee of actual rainfall."
        )

        return {
            "answer": answer,
            "source": "Turkana sub-county rainfall forecast dataset",
            "data": data,
        }

    data = get_historical_rainfall(
        subcounty,
        year,
        month
    )

    if data is None:
        return {
            "answer": (
                f"No historical rainfall record is available for "
                f"{subcounty} in {month_name} {year}."
            ),
            "source": None,
        }

    answer = (
        f"Recorded mean rainfall for {subcounty} in "
        f"{month_name} {year}: "
        f"{data['mean_rainfall_mm']:.2f} mm.\n\n"
        f"Median: {data['median_rainfall_mm']:.2f} mm.\n"
        f"Minimum spatial statistic: "
        f"{data['min_rainfall_mm']:.2f} mm.\n"
        f"Maximum spatial statistic: "
        f"{data['max_rainfall_mm']:.2f} mm.\n\n"
        "These are monthly spatial statistics, not daily "
        "rainfall measurements."
    )

    return {
        "answer": answer,
        "source": "Turkana historical sub-county rainfall dataset",
        "data": data,
    }
