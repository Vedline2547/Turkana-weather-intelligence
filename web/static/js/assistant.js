
document.addEventListener("DOMContentLoaded", () => {
    const assistantForm = document.getElementById("assistant-form");
    const questionInput = document.getElementById("assistant-question");
    const messagesContainer = document.getElementById("assistant-messages");
    const loadingIndicator = document.getElementById("assistant-loading");
    const sendButton = document.getElementById("assistant-send");
    const suggestionButtons = document.querySelectorAll(".suggestion-btn");

    if (
        !assistantForm ||
        !questionInput ||
        !messagesContainer ||
        !loadingIndicator ||
        !sendButton
    ) {
        console.error("Climate Assistant elements were not found.");
        return;
    }

    let chartCounter = 0;

    /**
     * Display a chat message safely.
     */
    function addMessage(message, sender, source = null) {
        const wrapper = document.createElement("div");
        wrapper.className = `assistant-message ${sender}`;

        const label = document.createElement("span");
        label.className = "message-label";
        label.textContent =
            sender === "user" ? "You" : "Turkana Climate Assistant";

        const bubble = document.createElement("div");
        bubble.className = "message-bubble";
        bubble.textContent = message;
        bubble.style.whiteSpace = "pre-wrap";

        wrapper.appendChild(label);
        wrapper.appendChild(bubble);

        if (source && sender === "bot") {
            const sourceElement = document.createElement("div");
            sourceElement.className = "message-source";
            sourceElement.textContent = `Source: ${source}`;
            wrapper.appendChild(sourceElement);
        }

        messagesContainer.appendChild(wrapper);
        messagesContainer.scrollTop = messagesContainer.scrollHeight;

        return wrapper;
    }

    /**
     * Render an annual rainfall trend chart.
     * Uses structured data returned by Flask, not AI-generated numbers.
     */
    function renderAnnualChart(container, data) {
        if (!window.Plotly) {
            console.error("Plotly is not available.");
            return;
        }

        if (!Array.isArray(data) || data.length === 0) {
            return;
        }

        const validRecords = data.filter((item) =>
            Number.isFinite(Number(item.year)) &&
            Number.isFinite(Number(item.total_rainfall_mm))
        );

        if (validRecords.length === 0) {
            return;
        }

        const years = validRecords.map((item) => item.year);
        const rainfall = validRecords.map((item) =>
            Number(item.total_rainfall_mm)
        );

        const chartContainer = document.createElement("div");
        chartContainer.className = "assistant-chart-container";
        chartContainer.id = `assistant-rainfall-chart-${++chartCounter}`;
        chartContainer.style.width = "100%";
        chartContainer.style.height = "360px";

        container.appendChild(chartContainer);

        const trace = {
            x: years,
            y: rainfall,
            type: "scatter",
            mode: "lines+markers",
            name: "Annual rainfall",
            line: {
                width: 3,
                shape: "linear"
            },
            marker: {
                size: 6
            },
            hovertemplate:
                "Year: %{x}<br>" +
                "Rainfall: %{y:.2f} mm<extra></extra>"
        };

        const layout = {
            title: {
                text: "Historical Annual Rainfall Trend",
                font: { size: 16 }
            },
            xaxis: {
                title: "Year",
                tickmode: "auto",
                nticks: 12
            },
            yaxis: {
                title: "Annual rainfall (mm)",
                rangemode: "tozero"
            },
            margin: {
                l: 65,
                r: 25,
                t: 55,
                b: 55
            },
            paper_bgcolor: "white",
            plot_bgcolor: "white",
            hovermode: "x unified",
            autosize: true
        };

        const config = {
            responsive: true,
            displaylogo: false,
            modeBarButtonsToRemove: ["lasso2d", "select2d"]
        };

        window.Plotly.newPlot(
            chartContainer,
            [trace],
            layout,
            config
        );

        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }

    /**
     * Display the assistant's response and optional chart.
     */
    function displayAssistantResponse(result) {
        const wrapper = addMessage(
            result.answer,
            "bot",
            result.source || null
        );

        // Annual trend responses contain structured year-by-year data.
        const isAnnualTrend =
            Array.isArray(result.data) &&
            result.data.length > 0 &&
            result.data.every((item) =>
                item.year !== undefined &&
                item.total_rainfall_mm !== undefined
            );

        if (isAnnualTrend) {
            renderAnnualChart(wrapper, result.data);
        }
    }

    /**
     * Control the loading indicator.
     */
    function setLoading(isLoading) {
        loadingIndicator.hidden = !isLoading;
        sendButton.disabled = isLoading;
        questionInput.disabled = isLoading;
        sendButton.textContent = isLoading ? "Sending..." : "Send";
    }

    /**
     * Send a question to Flask.
     */
    async function sendQuestion(question) {
        const cleanedQuestion = question.trim();

        if (!cleanedQuestion || sendButton.disabled) {
            return;
        }

        addMessage(cleanedQuestion, "user");

        questionInput.value = "";
        setLoading(true);

        try {
            const response = await fetch("/api/assistant/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json"
                },
                body: JSON.stringify({
                    question: cleanedQuestion
                })
            });

            const result = await response.json();

            if (!response.ok) {
                throw new Error(
                    result.error ||
                    "The assistant could not process your question."
                );
            }

            if (!result.answer) {
                throw new Error("The assistant returned an empty response.");
            }

            displayAssistantResponse(result);

        } catch (error) {
            console.error("Climate Assistant error:", error);

            addMessage(
                error.message || "Something went wrong. Please try again.",
                "bot"
            );

        } finally {
            setLoading(false);
            questionInput.focus();
        }
    }

    /**
     * Chat form submission.
     */
    assistantForm.addEventListener("submit", (event) => {
        event.preventDefault();

        if (!sendButton.disabled) {
            sendQuestion(questionInput.value);
        }
    });

    /**
     * Enter sends; Shift + Enter creates a new line.
     */
    questionInput.addEventListener("keydown", (event) => {
        if (
            event.key === "Enter" &&
            !event.shiftKey &&
            !event.isComposing
        ) {
            event.preventDefault();

            if (!sendButton.disabled) {
                assistantForm.requestSubmit();
            }
        }
    });

    /**
     * Suggested questions.
     */
    suggestionButtons.forEach((button) => {
        button.addEventListener("click", () => {
            if (sendButton.disabled) {
                return;
            }

            const question = button.dataset.question;

            if (question) {
                sendQuestion(question);
            }
        });
    });

    console.log("Turkana Climate Assistant loaded with chart support.");
});
