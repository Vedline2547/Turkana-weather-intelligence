
from datetime import date
from io import BytesIO

import pandas as pd

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    PageBreak,
    Flowable,
)


# ============================================================
# REPORT STYLING
# ============================================================

NAVY = colors.HexColor("#0B3764")
BLUE = colors.HexColor("#1261A0")
LIGHT_BLUE = colors.HexColor("#EAF4FF")
DARK = colors.HexColor("#172B43")
MUTED = colors.HexColor("#718198")
BORDER = colors.HexColor("#D8E3EF")


# ============================================================
# ANNUAL RAINFALL TREND CHART
# ============================================================

class AnnualTrendChart(Flowable):

    def __init__(self, years, rainfall, width=175 * mm, height=75 * mm):
        super().__init__()
        self.years = list(years)
        self.rainfall = list(rainfall)
        self.width = width
        self.height = height

    def draw(self):
        canvas = self.canv

        left = 18 * mm
        right = self.width - 5 * mm
        bottom = 14 * mm
        top = self.height - 8 * mm

        if not self.years:
            return

        maximum = max(self.rainfall) if self.rainfall else 1
        y_max = max(100, int((maximum * 1.15) / 100 + 1) * 100)

        x_step = (
            (right - left) / max(len(self.years) - 1, 1)
        )

        # Grid and Y-axis labels
        canvas.setFont("Helvetica", 7)
        canvas.setFillColor(MUTED)

        for value in range(0, y_max + 1, max(100, y_max // 5)):
            y = bottom + (value / y_max) * (top - bottom)

            canvas.setStrokeColor(BORDER)
            canvas.setLineWidth(0.4)
            canvas.line(left, y, right, y)

            canvas.drawRightString(
                left - 3,
                y - 2,
                str(value)
            )

        # Axis labels
        canvas.setStrokeColor(DARK)
        canvas.setLineWidth(0.8)
        canvas.line(left, bottom, left, top)
        canvas.line(left, bottom, right, bottom)

        # Rainfall trend line
        points = []

        for index, value in enumerate(self.rainfall):
            x = left + index * x_step
            y = bottom + (value / y_max) * (top - bottom)
            points.append((x, y))

        canvas.setStrokeColor(BLUE)
        canvas.setLineWidth(1.8)

        for index in range(len(points) - 1):
            canvas.line(
                points[index][0],
                points[index][1],
                points[index + 1][0],
                points[index + 1][1]
            )

        # Data points
        canvas.setFillColor(BLUE)

        for x, y in points:
            canvas.circle(x, y, 1.7, fill=1, stroke=0)

        # Year labels (every five years)
        canvas.setFillColor(MUTED)
        canvas.setFont("Helvetica", 6.5)

        for index, year in enumerate(self.years):
            if index % 5 == 0 or index == len(self.years) - 1:
                x = left + index * x_step
                canvas.saveState()
                canvas.translate(x, bottom - 4 * mm)
                canvas.rotate(45)
                canvas.drawString(0, 0, str(year))
                canvas.restoreState()

        # Chart axis description
        canvas.setFillColor(DARK)
        canvas.setFont("Helvetica-Bold", 8)
        canvas.drawString(left, self.height - 4 * mm,
                          "Annual rainfall (mm)")


# ============================================================
# PREPARE ANNUAL DATA
# ============================================================

def prepare_annual_data(data, subcounty):

    required_columns = {
        "subcounty",
        "year",
        "month",
        "mean_rainfall_mm"
    }

    missing = required_columns - set(data.columns)

    if missing:
        raise ValueError(
            f"Missing required columns: {', '.join(sorted(missing))}"
        )

    filtered = data[
        data["subcounty"].astype(str).str.lower()
        == subcounty.strip().lower()
    ].copy()

    if filtered.empty:
        raise ValueError(f"No rainfall data found for {subcounty}.")

    filtered["year"] = pd.to_numeric(
        filtered["year"], errors="coerce"
    )

    filtered["month"] = pd.to_numeric(
        filtered["month"], errors="coerce"
    )

    filtered["mean_rainfall_mm"] = pd.to_numeric(
        filtered["mean_rainfall_mm"], errors="coerce"
    )

    filtered = filtered.dropna(
        subset=["year", "month", "mean_rainfall_mm"]
    )

    annual_records = []

    for year, group in filtered.groupby("year"):

        complete_months = group["month"].nunique()

        if complete_months != 12:
            continue

        annual_total = group["mean_rainfall_mm"].sum()

        annual_records.append({
            "year": int(year),
            "rainfall_mm": round(float(annual_total), 2)
        })

    annual = pd.DataFrame(annual_records)

    if annual.empty:
        raise ValueError(
            f"No complete annual rainfall records found for {subcounty}."
        )

    return annual.sort_values("year").reset_index(drop=True)


# ============================================================
# GENERATE PDF REPORT
# ============================================================

def generate_annual_trend_pdf(data, subcounty):

    annual = prepare_annual_data(data, subcounty)

    wettest = annual.loc[annual["rainfall_mm"].idxmax()]
    driest = annual.loc[annual["rainfall_mm"].idxmin()]

    average = annual["rainfall_mm"].mean()

    pdf_buffer = BytesIO()

    document = SimpleDocTemplate(
        pdf_buffer,
        pagesize=A4,
        rightMargin=18 * mm,
        leftMargin=18 * mm,
        topMargin=18 * mm,
        bottomMargin=18 * mm
    )

    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportTitle",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=21,
        leading=26,
        textColor=NAVY,
        alignment=TA_CENTER,
        spaceAfter=6
    ))

    styles.add(ParagraphStyle(
        name="ReportSubtitle",
        parent=styles["Normal"],
        fontSize=10,
        textColor=MUTED,
        alignment=TA_CENTER,
        spaceAfter=18
    ))

    styles.add(ParagraphStyle(
        name="SectionHeading",
        parent=styles["Heading2"],
        fontSize=13,
        leading=17,
        textColor=NAVY,
        spaceBefore=12,
        spaceAfter=8
    ))

    styles.add(ParagraphStyle(
        name="ReportBody",
        parent=styles["BodyText"],
        fontSize=9,
        leading=14,
        textColor=DARK,
        alignment=TA_LEFT
    ))

    story = []

    # --------------------------------------------------------
    # TITLE
    # --------------------------------------------------------

    story.append(Paragraph(
        "TURKANA WEATHER INTELLIGENCE",
        styles["ReportTitle"]
    ))

    story.append(Paragraph(
        "ANNUAL HISTORICAL RAINFALL REPORT",
        styles["ReportSubtitle"]
    ))

    story.append(Paragraph(
        f"<b>Sub-county:</b> {subcounty}",
        styles["ReportBody"]
    ))

    story.append(Paragraph(
        f"<b>Reporting period:</b> "
        f"{int(annual['year'].min())}–{int(annual['year'].max())}",
        styles["ReportBody"]
    ))

    story.append(Paragraph(
        f"<b>Report generated:</b> {date.today().strftime('%d %B %Y')}",
        styles["ReportBody"]
    ))

    story.append(Spacer(1, 8 * mm))

    # --------------------------------------------------------
    # SUMMARY STATISTICS
    # --------------------------------------------------------

    story.append(Paragraph(
        "Rainfall Summary",
        styles["SectionHeading"]
    ))

    summary_data = [
        ["Average annual rainfall", "Wettest year", "Driest year"],
        [
            f"{average:.2f} mm",
            f"{int(wettest['year'])} "
            f"({wettest['rainfall_mm']:.2f} mm)",
            f"{int(driest['year'])} "
            f"({driest['rainfall_mm']:.2f} mm)"
        ]
    ]

    summary_table = Table(
        summary_data,
        colWidths=[55 * mm, 55 * mm, 55 * mm]
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTNAME", (0, 1), (-1, 1), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("BACKGROUND", (0, 1), (-1, 1), LIGHT_BLUE),
        ("TEXTCOLOR", (0, 1), (-1, 1), DARK),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 0.5, BORDER),
        ("INNERGRID", (0, 0), (-1, -1), 0.5, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 9),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 9),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 7 * mm))

    # --------------------------------------------------------
    # TREND CHART
    # --------------------------------------------------------

    story.append(Paragraph(
        "Historical Annual Rainfall Trend",
        styles["SectionHeading"]
    ))

    chart = AnnualTrendChart(
        annual["year"],
        annual["rainfall_mm"]
    )

    story.append(chart)

    story.append(Spacer(1, 5 * mm))

    # --------------------------------------------------------
    # ANNUAL DATA TABLE
    # --------------------------------------------------------

    story.append(Paragraph(
        "Annual Rainfall Records",
        styles["SectionHeading"]
    ))

    table_data = [
        ["Year", "Annual rainfall (mm)"]
    ]

    for _, record in annual.iterrows():
        table_data.append([
            str(int(record["year"])),
            f"{record['rainfall_mm']:.2f}"
        ])

    rainfall_table = Table(
        table_data,
        colWidths=[65 * mm, 100 * mm],
        repeatRows=1
    )

    rainfall_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), NAVY),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
        ("FONTSIZE", (0, 0), (-1, -1), 8),
        ("TEXTCOLOR", (0, 1), (-1, -1), DARK),
        ("ALIGN", (0, 0), (-1, -1), "CENTER"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1),
         [colors.white, LIGHT_BLUE]),
        ("GRID", (0, 0), (-1, -1), 0.35, BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))

    story.append(rainfall_table)

    # --------------------------------------------------------
    # DATA SOURCE AND METHODOLOGY
    # --------------------------------------------------------

    story.append(Spacer(1, 8 * mm))

    story.append(Paragraph(
        "Data Source and Methodology",
        styles["SectionHeading"]
    ))

    methodology = (
        "Historical rainfall data are derived from the CHIRPS gridded "
        "precipitation dataset. Monthly rainfall estimates are spatially "
        "summarised within the selected sub-county boundary. Annual values "
        "are calculated by summing the 12 monthly spatial mean rainfall "
        "estimates. Only years containing all 12 monthly records are included."
    )

    story.append(Paragraph(
        methodology,
        styles["ReportBody"]
    ))

    story.append(Spacer(1, 4 * mm))

    limitation = (
        "<b>Important interpretation:</b> Annual values represent sums of "
        "monthly spatial mean rainfall estimates. They are not direct "
        "rain-gauge measurements or total rainfall volume over the "
        "sub-county area. Gridded rainfall estimates may differ from "
        "conditions observed at individual locations."
    )

    story.append(Paragraph(
        limitation,
        styles["ReportBody"]
    ))

    # --------------------------------------------------------
    # FOOTER
    # --------------------------------------------------------

    def add_page_number(canvas, doc):
        canvas.saveState()
        canvas.setFont("Helvetica", 8)
        canvas.setFillColor(MUTED)

        canvas.drawString(
            18 * mm,
            10 * mm,
            "Turkana Weather Intelligence"
        )

        canvas.drawRightString(
            A4[0] - 18 * mm,
            10 * mm,
            f"Page {doc.page}"
        )

        canvas.restoreState()

    document.build(
        story,
        onFirstPage=add_page_number,
        onLaterPages=add_page_number
    )

    pdf_buffer.seek(0)

    return pdf_buffer
