document.addEventListener("DOMContentLoaded", () => {
    const menuButton = document.getElementById("menuButton");
    const navLinks = document.getElementById("navLinks");
    const message = document.getElementById("adminMessage");
    const searchInput = document.getElementById("adminSearch");
    const userList = document.getElementById("userList");

    if (menuButton && navLinks) {
        menuButton.addEventListener("click", () => {
            const isOpen = navLinks.classList.toggle("show");
            menuButton.setAttribute("aria-expanded", String(isOpen));
        });
    }

    if (!message || !userList) {
        console.error("Required admin page elements are missing.");
        return;
    }

    let allUsers = [];

    async function loadAdminData() {
        showMessage("Loading admin data…");

        try {
            const response = await fetch("/api/admin/users", {
                credentials: "same-origin",
                headers: {
                    "Accept": "application/json"
                }
            });

            if (response.status === 401) {
                window.location.href = "/login";
                return;
            }

            if (response.status === 403) {
                window.location.href = "/dashboard";
                return;
            }

            const contentType = response.headers.get("content-type") || "";

            if (!contentType.includes("application/json")) {
                throw new Error(
                    `The server returned HTTP ${response.status} instead of JSON.`
                );
            }

            const data = await response.json();

            if (!response.ok) {
                throw new Error(
                    data.error || `Unable to load admin data. HTTP ${response.status}`
                );
            }

            allUsers = Array.isArray(data.users) ? data.users : [];

            document.getElementById("totalUsers").textContent =
                String(data.total_users || 0);

            document.getElementById("totalPlots").textContent =
                String(data.total_plots || 0);

            document.getElementById("totalArea").textContent =
                String(data.total_area_acres || 0);

            renderUsers(allUsers);

            if (allUsers.length === 0) {
                showMessage("No registered users found yet.");
            } else {
                showMessage(
                    `Loaded ${allUsers.length} user account(s).`
                );
            }
        } catch (error) {
            console.error("Admin data loading failed:", error);
            showMessage(error.message, "error");
        }
    }

    function renderUsers(users) {
        userList.replaceChildren();

        if (users.length === 0) {
            const empty = document.createElement("div");
            empty.className = "plot-card";

            const heading = document.createElement("h3");
            heading.textContent = "No matching users";

            const text = document.createElement("p");
            text.textContent =
                "Try a different search term or clear the search box.";

            empty.append(heading, text);
            userList.appendChild(empty);
            return;
        }

        const fragment = document.createDocumentFragment();

        users.forEach((user) => {
            const card = document.createElement("article");
            card.className = "plot-card";

            const name = document.createElement("h3");
            name.textContent = user.name || `User #${user.id}`;

            const email = document.createElement("p");
            email.textContent = user.email || "No email recorded";

            const summary = document.createElement("p");
            summary.textContent =
                `${user.plot_count || 0} plot(s) | ` +
                `${user.total_area_acres || 0} acres total`;

            card.append(name, email, summary);

            if (Array.isArray(user.plots) && user.plots.length > 0) {
                const plotHeading = document.createElement("h4");
                plotHeading.textContent = "Land Details";

                card.appendChild(plotHeading);

                user.plots.forEach((plot) => {
                    const plotItem = document.createElement("p");
                    plotItem.textContent =
                        `${plot.name || "Unnamed plot"} — ` +
                        `${plot.location || "No location"} | ` +
                        `${plot.area_acres || 0} acres | ` +
                        `Previous crop: ${plot.previous_crop || "Not specified"}`;

                    card.appendChild(plotItem);
                });
            } else {
                const noPlots = document.createElement("p");
                noPlots.textContent = "No land plots recorded.";
                card.appendChild(noPlots);
            }

            fragment.appendChild(card);
        });

        userList.appendChild(fragment);
    }

    function filterUsers() {
        const query = (searchInput?.value || "").trim().toLowerCase();

        if (!query) {
            renderUsers(allUsers);
            return;
        }

        const filtered = allUsers.filter((user) => {
            const userText = [
                user.name,
                user.email
            ].join(" ").toLowerCase();

            const plotText = (user.plots || []).map((plot) => [
                plot.name,
                plot.location,
                plot.previous_crop,
                plot.season
            ].join(" ")).join(" ").toLowerCase();

            return userText.includes(query) || plotText.includes(query);
        });

        renderUsers(filtered);
    }

    function showMessage(text, type = "info") {
        message.textContent = text;
        message.classList.remove("flash-error", "flash-success");

        if (type === "error") {
            message.classList.add("flash-error");
        } else if (type === "success") {
            message.classList.add("flash-success");
        }
    }

    if (searchInput) {
        searchInput.addEventListener("input", filterUsers);
    }

    loadAdminData();
});