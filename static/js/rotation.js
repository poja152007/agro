document.addEventListener("DOMContentLoaded", () => {
    // ---------- Mobile navigation ----------


    const menuButton = document.getElementById("menuButton");
    const navLinks = document.getElementById("navLinks");


    if (menuButton && navLinks) {
        menuButton.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("show");


            menuButton.setAttribute(
                "aria-expanded",
                String(isOpen)
            );
        });
    }


    // ---------- Required page elements ----------


    const form = document.getElementById("rotationForm");
    const button = document.getElementById("generateRotationButton");
    const message = document.getElementById("rotationMessage");


    const seasonCount = document.getElementById("rotationSeasons");
    const startSeason = document.getElementById("rotationStartSeason");


    const timeline = document.getElementById("rotationTimeline");
    const explanation = document.getElementById("rotationExplanation");
    const warnings = document.getElementById("rotationWarnings");


    const saveButton = document.getElementById("saveRotationButton");
    const saveStatus = document.getElementById("saveRotationStatus");


    const requiredElements = [
        form,
        button,
        message,
        seasonCount,
        startSeason,
        timeline,
        explanation,
        warnings
    ];


    if (requiredElements.some((element) => !element)) {
        console.error(
            "Required rotation elements are missing. " +
            "Check the IDs in rotation.html."
        );


        if (message) {
            message.textContent =
                "The rotation page is missing required elements.";
        }


        if (button) {
            button.disabled = true;
        }


        return;
    }


    // Prevent normal form submission, including when no plot is selected.
    form.addEventListener("submit", handleSubmit);


    // ---------- Read plot ID from URL ----------


    const match = window.location.pathname.match(
        /^\/rotation\/(\d+)\/?$/
    );


    const plotId = match ? match[1] : null;
    let requestInProgress = false;
    let currentPlan = null;
    let currentStartSeason = null;
    let currentExplanation = null;


    if (!plotId) {
        button.disabled = true;


        if (saveButton) {
            saveButton.disabled = true;
        }


        setText("rotationPlanStatus", "No plot selected");


        showMessage(
            "No plot selected. Open the rotation planner from " +
            "a plot's recommendation page.",
            "error"
        );


        return;
    }


    // ---------- Prepare page ----------


    button.disabled = false;



    setText("rotationPlotName", `Plot #${plotId}`);
    setText("rotationPlanStatus", "Ready");


    setLink("recommendationLink", `/recommendation/${plotId}`);
    setLink("backToRecommendation", `/recommendation/${plotId}`);
    setLink("companionLink", `/companion/${plotId}`);


    showMessage(
        "Choose a starting season, then click Generate Rotation Plan."
    );


    if (saveButton) {
        saveButton.addEventListener("click", saveRotationPlan);
    }


    // ---------- Submit rotation request ----------


    async function handleSubmit(event) {
        event.preventDefault();


        if (!plotId || requestInProgress || !form.reportValidity()) {
            return;
        }


        const seasons = Number(seasonCount.value);
        const startingSeason = startSeason.value;


        if (!Number.isInteger(seasons) || seasons < 2 || seasons > 5) {
            showMessage("Choose between 2 and 5 seasons.", "error");
            return;
        }


        if (!["kharif", "rabi", "zaid"].includes(startingSeason)) {
            showMessage("Select a valid starting season.", "error");
            return;
        }


        requestInProgress = true;


        button.disabled = true;
        button.textContent = "Generating…";
        form.setAttribute("aria-busy", "true");


        timeline.replaceChildren();
        warnings.replaceChildren();
        explanation.textContent = "";


        removeCarbonSection();


        if (saveButton) {
            saveButton.disabled = true;
            saveButton.textContent = "Save Rotation Plan";
        }


        if (saveStatus) {
            saveStatus.textContent = "";
        }


        setText("rotationPlanStatus", "Generating");


        showMessage(
            "Checking crop rankings, rotation rules, and carbon estimate. Please wait."
        );


        // Stop waiting if the server does not respond within 30 seconds.
        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 30000);


        try {
            const response = await fetch(
                `/api/rotation/${plotId}`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    credentials: "same-origin",
                    signal: controller.signal,
                    body: JSON.stringify({
                        seasons: seasons,
                        start_season: startingSeason
                    })
                }
            );


            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }


            const contentType =
                response.headers.get("content-type") || "";


            if (!contentType.includes("application/json")) {
                throw new Error(
                    `The server returned HTTP ${response.status} ` +
                    "instead of JSON. Check the Flask terminal and " +
                    "confirm that the rotation API route exists."
                );
            }


            const data = await response.json();


            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to generate a plan. HTTP ${response.status}`
                );
            }


            validatePlan(data.rotation_plan);


            currentPlan = data.rotation_plan;
            currentStartSeason = data.start_season;
            currentExplanation = data.explanation;


            displayPlan(data);
            displayCarbonEstimate(data.carbon_estimate);


            if (saveButton) {
                saveButton.disabled = false;
                saveButton.textContent = "Save Rotation Plan";
            }


            showMessage(
                "Draft rotation generated. Review the carbon estimate, " +
                "reasons, and limitations below.",
                "success"
            );
        } catch (error) {
            console.error("Rotation generation failed:", error);


            currentPlan = null;
            currentStartSeason = null;
            currentExplanation = null;


            setText("rotationPlanStatus", "Not generated");


            const errorMessage = error.name === "AbortError"
                ? "The request timed out. Check the Flask server and try again."
                : error.message;


            showMessage(errorMessage, "error");


            const emptyMessage = document.createElement("p");
            emptyMessage.textContent =
                "No rotation plan was generated.";


            timeline.replaceChildren(emptyMessage);


            removeCarbonSection();


            if (saveButton) {
                saveButton.disabled = true;
            }
        } finally {
            clearTimeout(timeoutId);


            requestInProgress = false;
            button.disabled = false;
            button.textContent = "Generate Rotation Plan";


            form.removeAttribute("aria-busy");
        }
    }


    // ---------- Save generated plan ----------


    async function saveRotationPlan() {
        if (!plotId || !saveButton || saveButton.disabled) {
            return;
        }


        if (!currentPlan || !currentStartSeason) {
            setSaveStatus(
                "Generate a rotation plan before saving it.",
                true
            );
            return;
        }


        saveButton.disabled = true;
        saveButton.textContent = "Saving…";
        setSaveStatus("Saving rotation plan…", false);


        try {
            const response = await fetch(
                `/api/rotation/${plotId}/save`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    credentials: "same-origin",
                    body: JSON.stringify({
                        start_season: currentStartSeason,
                        rotation_plan: currentPlan,
                        explanation: currentExplanation
                    })
                }
            );


            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }


            const contentType =
                response.headers.get("content-type") || "";


            if (!contentType.includes("application/json")) {
                throw new Error(
                    "The server did not return JSON. " +
                    "Check the save API route and Flask terminal."
                );
            }


            const data = await response.json();


            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to save rotation plan. HTTP ${response.status}`
                );
            }


            setSaveStatus(
                `Rotation plan saved successfully (record #${data.recommendation_id}).`,
                false
            );


            saveButton.textContent = "Rotation Plan Saved";
        } catch (error) {
            console.error("Rotation plan saving failed:", error);


            setSaveStatus(error.message, true);
            saveButton.disabled = false;
            saveButton.textContent = "Save Rotation Plan";
        }
    }


    // ---------- Validate response ----------


    function validatePlan(plan) {
        if (!Array.isArray(plan) || plan.length === 0) {
            throw new Error("The server returned an empty rotation plan.");
        }


        for (const item of plan) {
            if (
                !item ||
                typeof item.crop !== "string" ||
                !item.crop.trim() ||
                !Number.isInteger(item.season) ||
                item.season < 1
            ) {
                throw new Error(
                    "The server returned an invalid rotation plan."
                );
            }
        }
    }


    // ---------- Display results ----------


    function displayPlan(data) {
        setText(
            "rotationPlotName",
            data.plot_name || `Plot #${plotId}`
        );


        setText(
            "rotationPreviousCrop",
            data.previous_crop
                ? formatCropName(data.previous_crop)
                : "Not specified"
        );


        setText(
            "rotationPlanStatus",
            `${data.rotation_plan.length}-season draft`
        );


        const cards = document.createDocumentFragment();


        data.rotation_plan.forEach((item) => {
            const card = document.createElement("article");
            card.className = "rotation-card";


            const seasonHeading = document.createElement("h4");
            seasonHeading.textContent = `Season ${item.season}`;


            const cropHeading = document.createElement("h2");
            cropHeading.textContent = formatCropName(item.crop);


            card.append(seasonHeading, cropHeading);


            if (item.family) {
                const family = document.createElement("p");
                family.textContent = `Family: ${item.family}`;
                card.appendChild(family);
            }


            if (item.reason) {
                const reason = document.createElement("p");
                reason.textContent = item.reason;
                card.appendChild(reason);
            }


            cards.appendChild(card);
        });


        timeline.replaceChildren(cards);


        explanation.textContent =
            data.explanation ||
            "Draft plan based on crop rankings and rotation rules.";


        warnings.replaceChildren();


        if (Array.isArray(data.warnings)) {
            data.warnings.forEach((warning) => {
                const item = document.createElement("li");
                item.textContent = String(warning);
                warnings.appendChild(item);
            });
        }
    }


    function removeCarbonSection() {
        const existingSection =
            document.getElementById("carbonEstimateSection");


        if (existingSection) {
            existingSection.remove();
        }
    }


    function displayCarbonEstimate(carbonEstimate) {
        removeCarbonSection();


        if (!carbonEstimate) {
            return;
        }


        const section = document.createElement("section");
        section.id = "carbonEstimateSection";
        section.className = "chart-card carbon-estimate-section";
        section.setAttribute(
            "aria-labelledby",
            "carbonEstimateHeading"
        );


        const heading = document.createElement("h2");
        heading.id = "carbonEstimateHeading";
        heading.textContent = "Carbon-Smart Rotation Estimate";
        section.appendChild(heading);


        const intro = document.createElement("p");
        intro.textContent =
            "This is a simplified prototype estimate of the potential " +
            "soil-carbon benefit of the selected rotation. It is not a " +
            "verified soil-carbon measurement or a tradable carbon credit.";
        section.appendChild(intro);


        const stats = document.createElement("div");
        stats.className = "stats-grid carbon-stats-grid";


        stats.appendChild(
            createCarbonStat(
                "Estimated Soil Carbon",
                `${carbonEstimate.estimated_soil_carbon_kg_per_ha_per_rotation} kg/ha`,
                "Potential additional soil organic carbon over the rotation."
            )
        );


        stats.appendChild(
            createCarbonStat(
                "Estimated CO2-Equivalent",
                `${carbonEstimate.estimated_co2e_kg} kg CO2e`,
                "Prototype estimate for the full plot area."
            )
        );


        stats.appendChild(
            createCarbonStat(
                "Mock Carbon Credit Bonus",
                carbonEstimate.mock_carbon_credit_bonus,
                "Prototype score only. Not a financial reward or tradable credit."
            )
        );


        section.appendChild(stats);


        const status = document.createElement("p");
        status.className = "carbon-status";
        status.textContent =
            `Sustainability status: ${formatStatus(
                carbonEstimate.sustainability_status
            )} • ` +
            `Legumes: ${carbonEstimate.legume_count} • ` +
            `Cover crops: ${carbonEstimate.cover_crop_count}`;
        section.appendChild(status);


        const tamilMessage = document.createElement("p");
        tamilMessage.className = "carbon-disclaimer";
        tamilMessage.textContent = carbonEstimate.message_ta;
        section.appendChild(tamilMessage);


        const englishMessage = document.createElement("p");
        englishMessage.className = "carbon-disclaimer";
        englishMessage.textContent = carbonEstimate.message_en;
        section.appendChild(englishMessage);


        if (
            Array.isArray(carbonEstimate.information_gaps) &&
            carbonEstimate.information_gaps.length > 0
        ) {
            const gapMessage = document.createElement("p");
            gapMessage.className = "carbon-disclaimer";
            gapMessage.textContent =
                "Information gaps: " +
                carbonEstimate.information_gaps
                    .map(formatCropName)
                    .join(", ") +
                ". These crops do not have carbon-factor records; this " +
                "does not mean they are low-carbon crops.";


            section.appendChild(gapMessage);
        }


        const assumptionsHeading = document.createElement("h3");
        assumptionsHeading.textContent = "Prototype Assumptions";
        section.appendChild(assumptionsHeading);


        const assumptionList = document.createElement("ul");


        const assumptions = carbonEstimate.assumptions || {};


        const assumptionItems = [
            `Residue retention assumed: ${
                Math.round(
                    Number(assumptions.residue_retention_fraction || 0) * 100
                )
            }%`,
            `Legume carbon bonus assumed: ${
                assumptions.legume_bonus_kg_carbon_per_ha || 0
            } kg carbon/ha`,
            `Cover-crop carbon bonus assumed: ${
                assumptions.cover_crop_bonus_kg_carbon_per_ha || 0
            } kg carbon/ha`,
            "Actual results depend on soil, climate, tillage, residues, " +
            "irrigation, and local management."
        ];


        assumptionItems.forEach((item) => {
            const listItem = document.createElement("li");
            listItem.textContent = item;
            assumptionList.appendChild(listItem);
        });


        section.appendChild(assumptionList);


        const planSection = document.getElementById("planHeading");


        if (planSection && planSection.closest(".chart-card")) {
            planSection
                .closest(".chart-card")
                .insertAdjacentElement("afterend", section);
        } else {
            const mainContainer =
                document.querySelector(".rotation-container");


            if (mainContainer) {
                mainContainer.appendChild(section);
            }
        }
    }


    function createCarbonStat(title, value, description) {
        const card = document.createElement("article");
        card.className = "stat-card carbon-stat-card";


        const heading = document.createElement("h2");
        heading.textContent = title;


        const valueText = document.createElement("p");
        valueText.className = "carbon-stat-value";
        valueText.textContent = String(value);


        const note = document.createElement("p");
        note.className = "carbon-stat-note";
        note.textContent = description;


        card.append(heading, valueText, note);
        return card;
    }


    function formatStatus(status) {
        const labels = {
            basic: "Basic",
            moderate: "Moderate",
            strong: "Strong"
        };


        return labels[status] || "Not assessed";
    }


    // ---------- Helpers ----------


    function setSaveStatus(text, isError) {
        if (!saveStatus) {
            return;
        }


        saveStatus.textContent = text;
        saveStatus.classList.toggle("save-error", Boolean(isError));
    }


    function showMessage(text, type = "info") {
        message.textContent = text;


        message.classList.remove(
            "flash-error",
            "flash-success"
        );


        if (type === "error") {
            message.classList.add("flash-error");
        } else if (type === "success") {
            message.classList.add("flash-success");
        }
    }


    function setText(id, text) {
        const element = document.getElementById(id);


        if (element) {
            element.textContent = String(text);
        }
    }


    function setLink(id, href) {
        const element = document.getElementById(id);


        if (element) {
            element.href = href;
        }
    }


    function formatCropName(value) {
        const crop = String(value).trim();


        const aliases = {
            kidneybeans: "Kidney Beans",
            mothbeans: "Moth Beans",
            mungbean: "Green Gram",
            blackgram: "Black Gram",
            pigeonpeas: "Pigeon Pea",
            chickpea: "Chickpea"
        };


        return aliases[crop.toLowerCase()] ||
            crop
                .replace(/_/g, " ")
                .replace(/\b\w/g, (letter) => letter.toUpperCase());
    }
});