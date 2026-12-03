document.addEventListener("DOMContentLoaded", () => {
    // ---------- Mobile navigation ----------


    const menuButton = document.getElementById("menuButton");
    const navLinks = document.getElementById("navLinks")
        || document.querySelector(".nav-links");


    if (menuButton && navLinks) {
        menuButton.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("show");


            menuButton.setAttribute(
                "aria-expanded",
                String(isOpen)
            );
        });
    }


    // ---------- Recommendation page ----------


    const cropHeading = document.getElementById("recommendedCrop");


    // ---------- Dashboard page ----------


    const totalPlots = document.getElementById("totalPlots");
    const latestCrop = document.getElementById("latestCrop");
    const rotationStatus = document.getElementById("rotationStatus");
    const soilHealth = document.getElementById("soilHealth");
    const plotList = document.getElementById("plotList");


    if (totalPlots && latestCrop && rotationStatus && soilHealth && plotList) {
        loadDashboard();
    }


    async function loadDashboard() {
        totalPlots.textContent = "…";
        latestCrop.textContent = "…";
        rotationStatus.textContent = "…";
        soilHealth.textContent = "…";


        plotList.replaceChildren();


        const loadingCard = document.createElement("div");
        loadingCard.className = "plot-card";


        const loadingHeading = document.createElement("h3");
        loadingHeading.textContent = "Loading your plots…";


        const loadingText = document.createElement("p");
        loadingText.textContent =
            "Fetching plots, recommendations, and rotation status.";


        loadingCard.append(loadingHeading, loadingText);
        plotList.appendChild(loadingCard);


        try {
            const response = await fetch("/api/dashboard", {
                headers: {
                    "Accept": "application/json"
                },
                credentials: "same-origin"
            });


            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }


            const contentType =
                response.headers.get("content-type") || "";


            if (!contentType.includes("application/json")) {
                throw new Error(
                    "The server did not return JSON. " +
                    "Check the dashboard API route and Flask terminal."
                );
            }


            const data = await response.json();


            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to load dashboard. HTTP ${response.status}`
                );
            }


            renderDashboard(data);
        } catch (error) {
            console.error("Dashboard loading failed:", error);


            totalPlots.textContent = "--";
            latestCrop.textContent = "--";
            rotationStatus.textContent = "--";
            soilHealth.textContent = "--";


            plotList.replaceChildren();


            const errorCard = document.createElement("div");
            errorCard.className = "plot-card";


            const errorHeading = document.createElement("h3");
            errorHeading.textContent =
                "Unable to load dashboard data";


            const errorText = document.createElement("p");
            errorText.textContent = error.message;


            errorCard.append(errorHeading, errorText);
            plotList.appendChild(errorCard);
        }
    }


    function renderDashboard(data) {
        const summary = data.summary || {};
        const plots = Array.isArray(data.plots) ? data.plots : [];
        const latest = summary.latest_recommendation;


        totalPlots.textContent = String(summary.total_plots ?? 0);


        latestCrop.textContent = latest
            ? formatCropName(latest.crop)
            : "No recommendations";


        const rotationPlans = Number(summary.total_rotation_plans ?? 0);


        rotationStatus.textContent = rotationPlans > 0
            ? `${rotationPlans} saved`
            : "No plans saved";


        soilHealth.textContent = plots.length > 0
            ? "Available"
            : "No plot data";


        renderPlotList(plots);
        publishDashboardData(data);
    }


    function renderPlotList(plots) {
        plotList.replaceChildren();


        if (plots.length === 0) {
            const emptyCard = document.createElement("div");
            emptyCard.className = "plot-card";


            const heading = document.createElement("h3");
            heading.textContent = "No plots added yet";


            const text = document.createElement("p");
            text.textContent =
                "Add your first farm plot to receive AI-based crop " +
                "recommendations and a sustainable rotation plan.";


            const action = document.createElement("div");
            action.className = "plot-actions";


            const link = document.createElement("a");
            link.className = "btn btn-primary";
            link.href = "/add_plot";
            link.textContent = "Add Plot";


            action.appendChild(link);
            emptyCard.append(heading, text, action);


            plotList.appendChild(emptyCard);
            return;
        }


        plots.forEach((plot) => {
            const card = document.createElement("article");
            card.className = "plot-card";


            const heading = document.createElement("h3");
            heading.textContent = plot.name || `Plot #${plot.id}`;


            const location = document.createElement("p");
            location.textContent = plot.location || "Location not specified";


            const details = document.createElement("p");
            details.textContent = [
                plot.area_acres ? `${plot.area_acres} acres` : null,
                plot.season ? formatCropName(plot.season) : null,
                plot.previous_crop
                    ? `Previous: ${formatCropName(plot.previous_crop)}`
                    : null
            ].filter(Boolean).join(" • ") || "Plot details incomplete";


            const status = document.createElement("p");
            status.textContent =
                `${plot.recommendation_count} recommendation(s) • ` +
                `${plot.rotation_plan_count} rotation plan(s)`;


            const actions = document.createElement("div");
            actions.className = "plot-actions";


            const recommendationLink = document.createElement("a");
            recommendationLink.className = "btn btn-primary";
            recommendationLink.href = `/recommendation/${plot.id}`;
            recommendationLink.textContent = "Recommendation";


            const rotationLink = document.createElement("a");
            rotationLink.className = "btn btn-outline";
            rotationLink.href = `/rotation/${plot.id}`;
            rotationLink.textContent = "Rotation";


            const companionLink = document.createElement("a");
            companionLink.className = "btn btn-outline";
            companionLink.href = `/companion/${plot.id}`;
            companionLink.textContent = "Companion";


            const deleteButton = document.createElement("button");
            deleteButton.type = "button";
            deleteButton.className = "btn btn-outline delete-plot-button";
            deleteButton.textContent = "Delete";
            deleteButton.addEventListener("click", () => {
                deletePlot(plot.id, plot.name || `Plot #${plot.id}`);
            });


            actions.append(
                recommendationLink,
                rotationLink,
                companionLink,
                deleteButton
            );


            card.append(heading, location, details, status, actions);
            plotList.appendChild(card);
        });
    }


    async function deletePlot(plotId, plotName) {
        const confirmed = window.confirm(
            `Delete "${plotName}" and all its saved recommendations? ` +
            "This cannot be undone."
        );


        if (!confirmed) {
            return;
        }


        try {
            const response = await fetch(`/api/plots/${plotId}`, {
                method: "DELETE",
                credentials: "same-origin",
                headers: {
                    "Accept": "application/json"
                }
            });


            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }


            const contentType =
                response.headers.get("content-type") || "";


            if (!contentType.includes("application/json")) {
                throw new Error(
                    `The server returned HTTP ${response.status} ` +
                    "instead of JSON. Check the delete API route."
                );
            }


            const data = await response.json();


            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to delete the plot. HTTP ${response.status}`
                );
            }


            await loadDashboard();
        } catch (error) {
            console.error("Plot deletion failed:", error);
            window.alert(error.message);
        }
    }


    function publishDashboardData(data) {
        window.AgroRotateDashboardData = data;


        document.dispatchEvent(
            new CustomEvent("agrorotate:dashboard-loaded", {
                detail: data
            })
        );
    }


    // Other pages do not need recommendation loading.
    if (!cropHeading) {
        return;
    }


    const confidenceFill = document.getElementById("confidenceFill");
    const confidenceText = document.getElementById("confidenceText");
    const recommendationList =
        document.getElementById("recommendationList");
    const saveButton =
        document.getElementById("saveRecommendationButton");
    const saveStatus =
        document.getElementById("saveRecommendationStatus");
    const resultHeader = document.querySelector(".result-header");
    const resultContainer = document.querySelector(".result-container");


    if (!confidenceFill || !confidenceText || !recommendationList) {
        console.error("Required recommendation elements are missing.");
        return;
    }


    const match = window.location.pathname.match(
        /^\/recommendation\/(\d+)\/?$/
    );


    if (!match) {
        cropHeading.textContent = "Select a plot first";
        confidenceText.textContent =
            "Open a plot from your dashboard.";


        confidenceFill.style.width = "0%";
        recommendationList.replaceChildren();


        if (saveButton) {
            saveButton.disabled = true;
        }


        return;
    }


    const plotId = match[1];


    // Keep the selected plot when moving between pages.
    const rotationLink = document.getElementById("viewRotationLink");
    const companionLink = document.getElementById("viewCompanionLink");


    if (rotationLink) {
        rotationLink.href = `/rotation/${plotId}`;
    }


    if (companionLink) {
        companionLink.href = `/companion/${plotId}`;
    }


    // Replace old loading placeholders.
    showSectionMessage(
        "rotationTimeline",
        "Open the full rotation planner to generate a draft sequence."
    );


    showSectionMessage(
        "companionTags",
        "Open the companion guide to view recorded relationships."
    );


    showSectionMessage(
        "avoidTags",
        "Avoidance and caution records are available in the companion guide."
    );


    loadRecommendations(plotId);


    async function loadRecommendations(id) {
        cropHeading.textContent = "Loading…";
        confidenceText.textContent = "Analyzing plot data…";
        confidenceFill.style.width = "0%";
        recommendationList.replaceChildren();


        removeWaterSections();


        if (saveButton) {
            saveButton.disabled = true;
            saveButton.textContent = "Save Recommendation";
        }


        if (saveStatus) {
            saveStatus.textContent = "";
        }


        try {
            const response = await fetch(`/api/recommend/${id}`, {
                headers: {
                    "Accept": "application/json"
                },
                credentials: "same-origin"
            });


            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }


            const contentType =
                response.headers.get("content-type") || "";


            if (!contentType.includes("application/json")) {
                throw new Error(
                    "The server did not return JSON. " +
                    "Check the API route and Flask terminal."
                );
            }


            const data = await response.json();


            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to load results. HTTP ${response.status}`
                );
            }


            renderWaterFilter(data);
            renderRecommendations(data);
        } catch (error) {
            console.error("Recommendation loading failed:", error);


            cropHeading.textContent = "Unable to load recommendations";
            confidenceText.textContent = error.message;
            confidenceFill.style.width = "0%";
            recommendationList.replaceChildren();


            if (saveButton) {
                saveButton.disabled = true;
            }
        }
    }


    function removeWaterSections() {
        const existingBanner = document.getElementById("waterFilterBanner");
        const suppressedSection =
            document.getElementById("suppressedWaterCrops");
        const unknownSection =
            document.getElementById("unknownWaterCrops");


        if (existingBanner) {
            existingBanner.remove();
        }


        if (suppressedSection) {
            suppressedSection.remove();
        }


        if (unknownSection) {
            unknownSection.remove();
        }
    }


    function renderWaterFilter(data) {
        const waterFilter = data.water_filter;


        if (!waterFilter) {
            return;
        }


        const banner = document.createElement("div");
        banner.id = "waterFilterBanner";
        banner.className = "flash-message";


        if (waterFilter.status === "restricted") {
            banner.classList.add("flash-error");
        } else if (waterFilter.status === "review_required") {
            banner.classList.add("flash-success");
        }


        const heading =
            waterFilter.status === "restricted"
                ? "Water Availability Warning"
                : "Water Availability Information";


        banner.innerHTML = `
            <strong>${heading}:</strong>
            ${escapeHtml(waterFilter.message_en)}
            <br>
            <small>
                This is a prototype water filter, not a field-validated
                irrigation plan. Confirm local irrigation availability and
                expert advice before planting.
            </small>
        `;


        if (resultHeader) {
            resultHeader.insertAdjacentElement("afterend", banner);
        } else if (resultContainer) {
            resultContainer.prepend(banner);
        }


        const suppressed = data.suppressed_recommendations || [];
        const unknown = data.unknown_water_demand || [];


        if (suppressed.length > 0) {
            const section = createWaterCropSection(
                "Suppressed High-Water-Demand Crops",
                suppressed,
                "water-suppressed"
            );


            section.id = "suppressedWaterCrops";
            resultContainer.appendChild(section);
        }


        if (unknown.length > 0) {
            const section = createWaterCropSection(
                "Crops With Unknown Water Demand",
                unknown,
                "water-unknown"
            );


            section.id = "unknownWaterCrops";
            resultContainer.appendChild(section);
        }
    }


    function createWaterCropSection(title, crops, warningClass) {
        const section = document.createElement("section");
        section.className = "chart-card water-crop-section";


        const heading = document.createElement("h3");
        heading.textContent = title;
        section.appendChild(heading);


        const list = document.createElement("div");
        list.className = "recommendation-list";


        if (!Array.isArray(crops) || crops.length === 0) {
            const empty = document.createElement("p");
            empty.textContent = "No crops are available in this category.";
            section.appendChild(empty);
            return section;
        }


        crops.forEach((crop) => {
            const card = document.createElement("article");
            card.className = `recommendation-card ${warningClass}`;


            const cropHeading = document.createElement("h3");
            cropHeading.textContent = formatCropName(crop.crop);


            const confidence = document.createElement("p");
            confidence.textContent =
                `Model confidence: ${Number(crop.confidence).toFixed(2)}%`;


            const demand = document.createElement("p");
            demand.textContent =
                `Water demand: ${formatWaterDemand(crop.water_demand)}`;


            const note = document.createElement("p");
            note.textContent = crop.water_note || "";


            card.append(cropHeading, confidence, demand, note);
            list.appendChild(card);
        });


        section.appendChild(list);
        return section;
    }


    function formatWaterDemand(value) {
        const demand = String(value || "unknown").toLowerCase();


        const labels = {
            low: "Low",
            medium: "Medium",
            high: "High",
            very_high: "Very High",
            unknown: "Unknown"
        };


        return labels[demand] || "Unknown";
    }


    function renderRecommendations(data) {
        const results = data.recommendations || [];


        if (!Array.isArray(results) || results.length === 0) {
            cropHeading.textContent = "No primary recommendations";
            confidenceText.textContent =
                "High-water-demand crops may have been suppressed.";


            confidenceFill.style.width = "0%";
            recommendationList.replaceChildren();


            if (saveButton) {
                saveButton.disabled = true;
            }


            return;
        }


        const best = results[0];


        cropHeading.textContent = formatCropName(best.crop);
        confidenceFill.style.width = `${best.confidence}%`;
        confidenceText.textContent =
            `Model confidence: ${best.confidence.toFixed(2)}%`;


        recommendationList.replaceChildren();


        results.slice(1).forEach((item) => {
            const card = document.createElement("article");
            card.className = "recommendation-card";


            const heading = document.createElement("h3");
            heading.textContent = formatCropName(item.crop);


            const description = document.createElement("p");
            description.textContent =
                `Model confidence: ${item.confidence.toFixed(2)}%`;


            const demand = document.createElement("p");
            demand.textContent =
                `Water demand: ${formatWaterDemand(item.water_demand)}`;


            card.append(heading, description, demand);
            recommendationList.appendChild(card);
        });


        if (saveButton) {
            saveButton.disabled = false;
            saveButton.dataset.crop = best.crop;
            saveButton.dataset.confidence = String(best.confidence);
        }
    }


    if (saveButton) {
        saveButton.addEventListener("click", () => {
            saveRecommendation(plotId);
        });
    }


    async function saveRecommendation(id) {
        if (!saveButton || saveButton.disabled) {
            return;
        }


        const crop = saveButton.dataset.crop;
        const confidence = saveButton.dataset.confidence;


        if (!crop || !confidence) {
            setSaveStatus(
                "Load a recommendation before saving it.",
                true
            );
            return;
        }


        saveButton.disabled = true;
        saveButton.textContent = "Saving…";
        setSaveStatus("Saving recommendation…", false);


        try {
            const response = await fetch(
                `/api/recommend/${id}/save`,
                {
                    method: "POST",
                    headers: {
                        "Content-Type": "application/json",
                        "Accept": "application/json"
                    },
                    body: JSON.stringify({
                        crop: crop,
                        confidence: Number(confidence)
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
                    `Unable to save recommendation. HTTP ${response.status}`
                );
            }


            setSaveStatus(
                `Saved '${formatCropName(data.recommended_crop)}' successfully.`,
                false
            );


            saveButton.textContent = "Recommendation Saved";
        } catch (error) {
            console.error("Recommendation saving failed:", error);


            setSaveStatus(error.message, true);
            saveButton.disabled = false;
            saveButton.textContent = "Save Recommendation";
        }
    }


    function setSaveStatus(message, isError) {
        if (!saveStatus) {
            return;
        }


        saveStatus.textContent = message;
        saveStatus.classList.toggle("save-error", Boolean(isError));
    }


    function showSectionMessage(elementId, message) {
        const container = document.getElementById(elementId);


        if (!container) {
            return;
        }


        const paragraph = document.createElement("p");
        paragraph.textContent = message;


        container.replaceChildren(paragraph);
    }


    function escapeHtml(value) {
        const div = document.createElement("div");
        div.textContent = String(value ?? "");
        return div.innerHTML;
    }


    function formatCropName(value) {
        const aliases = {
            kidneybeans: "Kidney Beans",
            mothbeans: "Moth Beans",
            mungbean: "Green Gram",
            blackgram: "Black Gram",
            pigeonpeas: "Pigeon Pea",
            chickpea: "Chickpea"
        };


        const crop = String(value || "").trim();


        return aliases[crop.toLowerCase()] ||
            crop
                .replace(/_/g, " ")
                .replace(/\b\w/g, (letter) => letter.toUpperCase());
    }
});