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

    // ---------- Page elements ----------

    const message = document.getElementById("companionMessage");
    const reloadButton = document.getElementById("reloadCompanions");
    const plotName = document.getElementById("companionPlotName");
    const cropName = document.getElementById("selectedCropName");

    const beneficial = document.getElementById("beneficialCompanions");
    const avoid = document.getElementById("avoidCompanions");
    const neutral = document.getElementById("neutralCompanions");
    const explanation = document.getElementById("companionExplanation");
    const warnings = document.getElementById("companionWarnings");

    const requiredElements = [
        message,
        reloadButton,
        plotName,
        cropName,
        beneficial,
        avoid,
        explanation,
        warnings
    ];

    if (requiredElements.some((element) => !element)) {
        console.error(
            "Companion page elements are missing. Check the HTML IDs."
        );

        if (message) {
            message.textContent =
                "The companion page is missing required elements.";
        }

        return;
    }

    // ---------- Read plot ID from URL ----------

    const plotId = getPlotIdFromUrl();

    if (!plotId) {
        reloadButton.disabled = true;

        showMessage(
            "No plot selected. Open companion advice from " +
            "a plot's recommendation page.",
            "error"
        );

        return;
    }

    let loading = false;

    plotName.textContent = `Plot #${plotId}`;

    setLink("recommendationLink", `/recommendation/${plotId}`);
    setLink("backToRecommendation", `/recommendation/${plotId}`);
    setLink("rotationLink", `/rotation/${plotId}`);

    reloadButton.disabled = false;
    reloadButton.addEventListener("click", loadCompanions);

    // Load automatically when the page opens.
    loadCompanions();

    // ---------- Load companion advice ----------

    async function loadCompanions() {
        if (loading) {
            return;
        }

        loading = true;
        reloadButton.disabled = true;
        reloadButton.textContent = "Loading…";

        cropName.textContent = "Loading…";
        beneficial.replaceChildren();
        avoid.replaceChildren();

        if (neutral) {
            neutral.replaceChildren();
        }

        warnings.replaceChildren();
        explanation.textContent = "";

        showMessage("Loading companion-planting records…");

        const controller = new AbortController();
        const timeoutId = setTimeout(() => controller.abort(), 30000);

        try {
            const response = await fetch(
                `/api/companions/${plotId}`,
                {
                    headers: {
                        "Accept": "application/json"
                    },
                    credentials: "same-origin",
                    signal: controller.signal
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
                    "instead of JSON. Check the Flask terminal " +
                    "and companion API route."
                );
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to load advice. HTTP ${response.status}`
                );
            }

            if (
                typeof data.crop !== "string" ||
                !data.crop.trim() ||
                !Array.isArray(data.companions) ||
                !Array.isArray(data.avoid)
            ) {
                throw new Error(
                    "The server returned an unexpected response format."
                );
            }

            plotName.textContent =
                data.plot_name || `Plot #${plotId}`;

            cropName.textContent = formatCropName(data.crop);

            renderCompanions(
                beneficial,
                data.companions,
                "tag-success",
                "No beneficial companion records were found for this crop."
            );

            renderCompanions(
                avoid,
                data.avoid,
                "tag-danger",
                "No avoid or caution records were found. " +
                "This does not confirm compatibility."
            );

            if (neutral) {
                renderCompanions(
                    neutral,
                    Array.isArray(data.neutral) ? data.neutral : [],
                    "tag-neutral",
                    "No neutral or unrecognized relationship records were found."
                );
            }

            explanation.textContent =
                data.explanation ||
                "Relationships are loaded from the project CSV.";

            warnings.replaceChildren();

            if (Array.isArray(data.warnings)) {
                data.warnings.forEach((warning) => {
                    const item = document.createElement("li");
                    item.textContent = String(warning);
                    warnings.appendChild(item);
                });
            }

            showMessage(
                "Companion records loaded. Review the limitations below.",
                "success"
            );
        } catch (error) {
            console.error("Companion loading failed:", error);

            cropName.textContent = "Unavailable";

            const errorMessage = error.name === "AbortError"
                ? "The request timed out. Check Flask and try again."
                : error.message;

            showMessage(errorMessage, "error");

            renderCompanions(
                beneficial,
                [],
                "tag-success",
                "No data loaded."
            );

            renderCompanions(
                avoid,
                [],
                "tag-danger",
                "No data loaded."
            );

            if (neutral) {
                renderCompanions(
                    neutral,
                    [],
                    "tag-neutral",
                    "No data loaded."
                );
            }
        } finally {
            clearTimeout(timeoutId);

            loading = false;
            reloadButton.disabled = false;
            reloadButton.textContent = "Reload Advice";
        }
    }

    // ---------- Render companion records ----------

    function renderCompanions(container, entries, className, emptyText) {
        container.replaceChildren();

        if (!Array.isArray(entries) || entries.length === 0) {
            const paragraph = document.createElement("p");
            paragraph.textContent = emptyText;
            container.appendChild(paragraph);
            return;
        }

        entries.forEach((entry) => {
            const crop = typeof entry === "string"
                ? entry
                : entry.crop;

            const relationship = typeof entry === "string"
                ? ""
                : entry.relationship;

            const direction = typeof entry === "string"
                ? ""
                : entry.direction;

            const tag = document.createElement("span");
            tag.classList.add("companion-tag", className);

            const cropText = formatCropName(crop);

            if (relationship) {
                tag.textContent = `${cropText} (${relationship})`;
            } else {
                tag.textContent = cropText;
            }

            if (direction === "reverse") {
                tag.title =
                    "This relationship was recorded with this crop as crop_b.";
            }

            container.appendChild(tag);
        });
    }

    // ---------- Helpers ----------

    function showMessage(text, type = "info") {
        message.textContent = text;
        message.classList.remove("flash-error", "flash-success");

        if (type === "error") {
            message.classList.add("flash-error");
        } else if (type === "success") {
            message.classList.add("flash-success");
        }
    }

    function setLink(id, href) {
        const element = document.getElementById(id);

        if (element) {
            element.href = href;
        }
    }

    function getPlotIdFromUrl() {
        const match = window.location.pathname.match(
            /^\/companion\/(\d+)\/?$/
        );

        return match ? Number(match[1]) : null;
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