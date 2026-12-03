document.addEventListener("DOMContentLoaded", () => {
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



    const form = document.getElementById("soilSnapForm");
    const photoInput = document.getElementById("soilPhoto");
    const analyzeButton = document.getElementById("analyzeSoilButton");
    const message = document.getElementById("soilSnapMessage");
    const resultSection = document.getElementById("soilSnapResult");
    const predictedTexture = document.getElementById("predictedTexture");
    const confidenceFill = document.getElementById("soilConfidenceFill");
    const confidenceText = document.getElementById("soilConfidenceText");
    const probabilityTags = document.getElementById("soilProbabilityTags");
    const historySection = document.getElementById("soilPhotoHistory");
    const historyList = document.getElementById("soilPhotoHistoryList");
    const englishDisclaimer =
        document.getElementById("soilSnapDisclaimer");
    const tamilDisclaimer =
        document.getElementById("soilSnapDisclaimerTamil");



    if (
        !form ||
        !photoInput ||
        !analyzeButton ||
        !message ||
        !resultSection ||
        !predictedTexture ||
        !confidenceFill ||
        !confidenceText ||
        !probabilityTags
    ) {
        console.error(
            "Required SoilSnap elements are missing. " +
            "Check the IDs in soil_snap.html."
        );



        if (message) {
            message.textContent =
                "The SoilSnap page is missing required elements.";
        }



        if (analyzeButton) {
            analyzeButton.disabled = true;
        }



        return;
    }



    form.addEventListener("submit", analyzeSoilPhoto);



    if (historySection && historyList) {
        loadSoilPhotoHistory();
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



    function escapeHtml(value) {
        const element = document.createElement("div");
        element.textContent = String(value ?? "");
        return element.innerHTML;
    }



    function formatTextureName(value) {
        return String(value || "")
            .trim()
            .replace(/_/g, " ")
            .replace(/\b\w/g, (letter) => letter.toUpperCase());
    }



    function formatDateTime(value) {
        if (!value) {
            return "—";
        }



        const date = new Date(value);



        if (Number.isNaN(date.getTime())) {
            return escapeHtml(value);
        }



        return date.toLocaleString();
    }



    function resetResult() {
        resultSection.hidden = true;
        predictedTexture.textContent = "—";
        confidenceFill.style.width = "0%";
        confidenceText.textContent =
            "Model confidence will appear here.";



        probabilityTags.innerHTML = `
            <span class="companion-tag tag-neutral">
                Waiting for analysis…
            </span>
        `;
    }



    function renderResult(data) {
        resultSection.hidden = false;



        const analysisId = data.analysis_id
            ? `Analysis #${escapeHtml(data.analysis_id)}`
            : "Preliminary estimate";



        predictedTexture.textContent = formatTextureName(
            data.predicted_texture
        );



        const confidence = Number(data.confidence) || 0;



        confidenceFill.style.width = `${confidence}%`;
        confidenceText.textContent =
            `${analysisId} • Model confidence: ` +
            `${confidence.toFixed(2)}%`;



        probabilityTags.innerHTML = "";



        const probabilities = data.probabilities || {};



        Object.entries(probabilities)
            .sort((a, b) => b[1] - a[1])
            .forEach(([texture, probability]) => {
                const tag = document.createElement("span");
                tag.className = "companion-tag tag-neutral";



                tag.textContent =
                    `${formatTextureName(texture)}: ` +
                    `${Number(probability).toFixed(2)}%`;



                probabilityTags.appendChild(tag);
            });



        if (data.message_en && englishDisclaimer) {
            englishDisclaimer.textContent = data.message_en;
        }



        if (data.message_ta && tamilDisclaimer) {
            tamilDisclaimer.textContent = data.message_ta;
        }



        if (historySection && historyList) {
            loadSoilPhotoHistory();
        }
    }



    async function loadSoilPhotoHistory() {
        historyList.innerHTML = `
            <li class="companion-tag tag-neutral">
                Loading past SoilSnap results…
            </li>
        `;



        try {
            const response = await fetch(
                "/api/soil-photo/history",
                {
                    method: "GET",
                    credentials: "same-origin"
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
                    "The server did not return JSON for SoilSnap history."
                );
            }



            const data = await response.json();



            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to load SoilSnap history. HTTP ${response.status}`
                );
            }



            renderSoilPhotoHistory(data.analyses || []);
        } catch (error) {
            console.error("SoilSnap history could not be loaded:", error);



            historyList.innerHTML = `
                <li class="companion-tag tag-error">
                    ${escapeHtml(
                        error.message ||
                        "Unable to load past SoilSnap results."
                    )}
                </li>
            `;
        }
    }



    function renderSoilPhotoHistory(analyses) {
        historyList.innerHTML = "";



        if (!analyses.length) {
            historyList.innerHTML = `
                <li class="companion-tag tag-neutral">
                    No past SoilSnap results yet.
                </li>
            `;



            return;
        }



        analyses.forEach((analysis) => {
            const item = document.createElement("li");
            item.className = "soil-photo-history-item";



            const texture = formatTextureName(
                analysis.predicted_texture
            );



            const confidence = Number(analysis.confidence) || 0;



            item.innerHTML = `
                <strong>
                    ${escapeHtml(texture)}
                </strong>
                <span class="companion-tag tag-neutral">
                    ${confidence.toFixed(2)}% confidence
                </span>
                <span class="companion-tag tag-neutral">
                    ${escapeHtml(formatDateTime(analysis.created_at))}
                </span>
                <span class="companion-tag tag-neutral">
                    Analysis #${escapeHtml(analysis.id)}
                </span>
            `;



            historyList.appendChild(item);
        });
    }



    async function analyzeSoilPhoto(event) {
        event.preventDefault();



        const file = photoInput.files[0];



        if (!file) {
            showMessage(
                "Select a soil photo before analyzing it.",
                "error"
            );
            return;
        }



        const allowedTypes = [
            "image/jpeg",
            "image/jpg",
            "image/png"
        ];



        if (!allowedTypes.includes(file.type)) {
            showMessage(
                "Upload a JPG, JPEG, or PNG soil photo.",
                "error"
            );
            return;
        }



        if (file.size > 8 * 1024 * 1024) {
            showMessage(
                "The soil photo must be 8 MB or smaller.",
                "error"
            );
            return;
        }



        const formData = new FormData();
        formData.append("soil_photo", file);



        analyzeButton.disabled = true;
        analyzeButton.textContent =
            "Analyzing… / பகுப்பாய்வு செய்யப்படுகிறது…";



        resetResult();
        showMessage(
            "Analyzing the soil photo. Please wait."
        );



        const controller = new AbortController();
        const timeoutId = setTimeout(
            () => controller.abort(),
            30000
        );



        try {
            const response = await fetch(
                "/api/soil-photo/analyze",
                {
                    method: "POST",
                    credentials: "same-origin",
                    body: formData,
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
                    "The server did not return JSON. Check the Flask " +
                    "terminal and confirm the SoilSnap API route."
                );
            }



            const data = await response.json();



            if (!response.ok) {
                throw new Error(
                    data.error ||
                    `Unable to analyze the photo. HTTP ${response.status}`
                );
            }



            renderResult(data);
            showMessage(
                "Preliminary soil-texture estimate generated and saved.",
                "success"
            );
        } catch (error) {
            console.error("Soil-photo analysis failed:", error);



            const errorMessage = error.name === "AbortError"
                ? "The request timed out. Check the Flask server and try again."
                : error.message;



            showMessage(errorMessage, "error");
        } finally {
            clearTimeout(timeoutId);



            analyzeButton.disabled = false;
            analyzeButton.textContent =
                "Analyze Soil Photo / மண் புகைப்படத்தை பகுப்பாய்வு செய்யவும்";
        }
    }
});