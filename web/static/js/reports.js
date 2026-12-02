document.addEventListener("DOMContentLoaded", () => {

    // ========================================================
    // ELEMENTS
    // ========================================================

    const historicalSubcounty = document.getElementById(
        "historical-report-subcounty"
    );

    const historicalYear = document.getElementById(
        "historical-report-year"
    );

    const annualTrendSubcounty = document.getElementById(
        "annual-trend-subcounty"
    );

    const annualComparisonYear = document.getElementById(
        "annual-comparison-year"
    );

    const historicalButton = document.getElementById(
        "download-historical-btn"
    );

    const annualTrendButton = document.getElementById(
        "download-annual-trend-btn"
    );

    const annualTrendPdfButton = document.getElementById(
        "download-annual-trend-pdf-btn"
    );

    const annualComparisonButton = document.getElementById(
        "download-annual-comparison-btn"
    );


    // ========================================================
    // DOWNLOAD HELPER
    // ========================================================

    function downloadReport(url) {

        const link = document.createElement("a");

        link.href = url;
        link.style.display = "none";

        document.body.appendChild(link);

        link.click();

        document.body.removeChild(link);
    }


    // ========================================================
    // YEAR VALIDATION
    // ========================================================

    function validateYear(value, minimum, maximum) {

        if (value === "") {
            return true;
        }

        const year = Number(value);

        return (
            Number.isInteger(year) &&
            year >= minimum &&
            year <= maximum
        );
    }


    // ========================================================
    // HISTORICAL RAINFALL CSV DOWNLOAD
    // ========================================================

    if (historicalButton) {

        historicalButton.addEventListener("click", () => {

            const subcounty = historicalSubcounty.value;
            const year = historicalYear.value.trim();

            if (!validateYear(year, 1981, 2026)) {
                alert("Please enter a valid year between 1981 and 2026.");
                return;
            }

            const params = new URLSearchParams();

            if (subcounty !== "All") {
                params.set("subcounty", subcounty);
            }

            if (year !== "") {
                params.set("year", year);
            }

            const url = (
                "/api/reports/historical.csv?" +
                params.toString()
            );

            downloadReport(url);

        });

    }


    // ========================================================
    // ANNUAL TREND CSV DOWNLOAD
    // ========================================================

    if (annualTrendButton) {

        annualTrendButton.addEventListener("click", () => {

            const subcounty = annualTrendSubcounty.value;

            if (!subcounty) {
                alert("Please select a sub-county.");
                return;
            }

            const params = new URLSearchParams({
                subcounty: subcounty
            });

            const url = (
                "/api/reports/annual-trend.csv?" +
                params.toString()
            );

            downloadReport(url);

        });

    }


    // ========================================================
    // ANNUAL TREND PDF DOWNLOAD
    // ========================================================

    if (annualTrendPdfButton) {

        annualTrendPdfButton.addEventListener("click", () => {

            const subcounty = annualTrendSubcounty.value;

            if (!subcounty) {
                alert("Please select a sub-county.");
                return;
            }

            const params = new URLSearchParams({
                subcounty: subcounty
            });

            const url = (
                "/api/reports/annual-trend.pdf?" +
                params.toString()
            );

            downloadReport(url);

        });

    }


    // ========================================================
    // ANNUAL COMPARISON CSV DOWNLOAD
    // ========================================================

    if (annualComparisonButton) {

        annualComparisonButton.addEventListener("click", () => {

            const year = annualComparisonYear.value.trim();

            if (!validateYear(year, 1981, 2026) || year === "") {
                alert("Please enter a valid year between 1981 and 2026.");
                return;
            }

            const params = new URLSearchParams({
                year: year
            });

            const url = (
                "/api/reports/annual-comparison.csv?" +
                params.toString()
            );

            downloadReport(url);

        });

    }


    console.log("Rainfall report downloads initialized successfully.");

});