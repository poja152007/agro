document.addEventListener("DOMContentLoaded", () => {
    const feedbackSummary = document.getElementById("outcomeFeedbackSummary");
 
    const evidenceList = document.getElementById("localEvidenceList");

    const form = document.getElementById("outcomeFeedbackForm");
    const plotSelect = document.getElementById("feedbackPlot");
    const recommendationSelect = document.getElementById("feedbackRecommendation");
    const cropInput = document.getElementById("cropGrown");
    const seasonSelect = document.getElementById("feedbackSeason");
    const outcomeSelect = document.getElementById("outcomeStatus");
    const yieldInput = document.getElementById("yieldObserved");
    const yieldUnitInput = document.getElementById("yieldUnit");
    const pestSelect = document.getElementById("pestIssue");
    const waterSelect = document.getElementById("waterShortage");
    const notesInput = document.getElementById("farmerNotes");
    const consentCheckbox = document.getElementById("consentAnonymousUse");
    const saveButton = document.getElementById("saveOutcomeButton");
    const statusText = document.getElementById("outcomeFeedbackStatus");

    if (feedbackSummary) {
        loadOutcomeFeedback();
    }

    if (evidenceList) {
        loadLocalEvidence();
    }

    if (form && plotSelect) {
        loadPlotOptions();
        form.addEventListener("submit", saveOutcome);
    }

    async function loadPlotOptions() {
        try {
            const response = await fetch("/api/dashboard", {
                headers: { "Accept": "application/json" },
                credentials: "same-origin"
            });

            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load plots.");
            }

            (data.plots || []).forEach((plot) => {
                const option = document.createElement("option");
                option.value = plot.id;
                option.textContent = plot.name || `Plot #${plot.id}`;
                plotSelect.appendChild(option);
            });

            plotSelect.addEventListener("change", loadRecommendationOptions);
        } catch (error) {
            console.error(error);
            statusText.textContent = error.message;
        }
    }

    async function loadRecommendationOptions() {
        recommendationSelect.replaceChildren();

        const defaultOption = document.createElement("option");
        defaultOption.value = "";
        defaultOption.textContent = "No linked recommendation";
        recommendationSelect.appendChild(defaultOption);

        const plotId = plotSelect.value;

        if (!plotId) {
            return;
        }

        try {
            const response = await fetch("/api/dashboard", {
                headers: { "Accept": "application/json" },
                credentials: "same-origin"
            });

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load recommendations.");
            }

            (data.recommendations || [])
                .filter((item) => String(item.plot_id) === String(plotId))
                .forEach((item) => {
                    const option = document.createElement("option");
                    option.value = item.id;
                    option.textContent =
                        `#${item.id} • ${formatCropName(item.recommended_crop)}`;
                    recommendationSelect.appendChild(option);
                });
        } catch (error) {
            console.error(error);
        }
    }

    async function saveOutcome(event) {
        event.preventDefault();

        const plotId = plotSelect.value;
        const crop = cropInput.value.trim();
        const yieldValue = yieldInput.value;

        if (!plotId || !crop || !seasonSelect.value || !outcomeSelect.value) {
            setStatus("Fill plot, crop, season, and outcome.", true);
            return;
        }

        if (!consentCheckbox.checked) {
            setStatus(
                "Provide consent for anonymized local-evidence use.",
                true
            );
            return;
        }

        const payload = {
            plot_id: Number(plotId),
            recommendation_id: recommendationSelect.value
                ? Number(recommendationSelect.value)
                : null,
            crop_grown: crop,
            season: seasonSelect.value,
            outcome_status: outcomeSelect.value,
            yield_observed: yieldValue ? Number(yieldValue) : null,
            yield_unit: yieldUnitInput.value.trim() || null,
            pest_or_disease_issue: pestSelect.value,
            water_shortage: waterSelect.value,
            farmer_notes: notesInput.value.trim() || null,
            consent_anonymous_use: true
        };

        saveButton.disabled = true;
        saveButton.textContent = "Saving…";
        setStatus("Saving outcome…", false);

        try {
            const response = await fetch("/api/outcome-feedback", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                    "Accept": "application/json"
                },
                credentials: "same-origin",
                body: JSON.stringify(payload)
            });

            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to save outcome. HTTP ${response.status}`
                );
            }

            setStatus("Outcome feedback saved successfully.", false);
            form.reset();
            recommendationSelect.replaceChildren();

            const defaultOption = document.createElement("option");
            defaultOption.value = "";
            defaultOption.textContent = "No linked recommendation";
            recommendationSelect.appendChild(defaultOption);
        } catch (error) {
            console.error(error);
            setStatus(error.message, true);
        } finally {
            saveButton.disabled = false;
            saveButton.textContent = "Save Outcome";
        }
    }

    function setStatus(message, isError) {
        statusText.textContent = message;
        statusText.classList.toggle("save-error", Boolean(isError));
    }

    async function loadOutcomeFeedback() {
        feedbackSummary.textContent =
    "Loading your outcome feedback… / உங்கள் முடிவு கருத்தை ஏற்றுகிறது…";

        try {
            const response = await fetch("/api/outcome-feedback", {
                headers: { "Accept": "application/json" },
                credentials: "same-origin"
            });

            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load outcome feedback.");
            }

            renderFeedbackSummary(data.feedback || []);
        } catch (error) {
            console.error(error);
            feedbackSummary.textContent = error.message;
        }
    }

    function renderFeedbackSummary(records) {
        feedbackSummary.replaceChildren();

        if (!records.length) {
            const text = document.createElement("p");
            text.textContent = "No outcome feedback recorded yet. / இன்னும் முடிவு கருத்து பதிவு செய்யப்படவில்லை.";
            feedbackSummary.appendChild(text);
            return;
        }

        const counts = {
            good: 0,
            moderate: 0,
            poor: 0,
            crop_failed: 0
        };

        records.forEach((item) => {
            if (counts[item.outcome_status] !== undefined) {
                counts[item.outcome_status] += 1;
            }
        });

        const text = document.createElement("p");
        text.textContent =
            `${records.length} outcome record(s): ` +
            `${counts.good} good, ${counts.moderate} moderate, ` +
            `${counts.poor} poor, ${counts.crop_failed} crop failed.`;

        feedbackSummary.appendChild(text);
    }

    async function loadLocalEvidence() {
        evidenceList.textContent =
    "Loading local evidence… / உள்ளூர் ஆதாரத்தை ஏற்றுகிறது…";

        try {
            const response = await fetch("/api/local-evidence", {
                headers: { "Accept": "application/json" },
                credentials: "same-origin"
            });

            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(data.error || "Unable to load local evidence.");
            }

            renderLocalEvidence(data.local_evidence || []);
        } catch (error) {
            console.error(error);
            evidenceList.textContent = error.message;
        }
    }

    function renderLocalEvidence(records) {
        evidenceList.replaceChildren();

        if (!records.length) {
            const text = document.createElement("p");
           text.textContent =
    "No anonymized local evidence available yet. / இன்னும் அநாமதேய உள்ளூர் ஆதாரம் கிடைக்கவில்லை.";
            evidenceList.appendChild(text);
            return;
        }

        records.forEach((item) => {
            const card = document.createElement("div");
            card.className = "local-evidence-card";

            const heading = document.createElement("h4");
            heading.textContent = formatCropName(item.crop);

            const details = document.createElement("p");
            details.textContent =
                `${item.total_reports} report(s) • ` +
                `${item.good} good • ${item.moderate} moderate • ` +
                `${item.poor} poor • ${item.crop_failed} crop failed`;

            const risks = document.createElement("p");
            risks.textContent =
                `Major water shortage: ${item.major_water_shortage} • ` +
                `Major pest/disease: ${item.major_pest_or_disease}`;

            card.append(heading, details, risks);
            evidenceList.appendChild(card);
        });
    }

    function formatCropName(value) {
        return String(value || "")
            .replace(/_/g, " ")
            .replace(/\b\w/g, (letter) => letter.toUpperCase());
    }
});