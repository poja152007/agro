document.addEventListener("DOMContentLoaded", () => {
    const soilCanvas = document.getElementById("soilChart");
    const cropCanvas = document.getElementById("cropChart");

    if (!soilCanvas || !cropCanvas) {
        return;
    }

    if (typeof Chart === "undefined") {
        console.error(
            "Chart.js is not loaded. Check the Chart.js script tag " +
            "in dashboard.html."
        );

        return;
    }

    let soilChart = null;
    let cropChart = null;

    document.addEventListener(
        "agrorotate:dashboard-loaded",
        (event) => {
            renderCharts(event.detail);
        }
    );

    if (window.AgroRotateDashboardData) {
        renderCharts(window.AgroRotateDashboardData);
    }

    function renderCharts(data) {
        if (!data || typeof data !== "object") {
            return;
        }

        renderSoilChart(Array.isArray(data.plots) ? data.plots : []);
        renderCropChart(
            Array.isArray(data.recommendations)
                ? data.recommendations
                : []
        );
    }

    function renderSoilChart(plots) {
        const plotsWithSoil = plots.filter((plot) => {
            return (
                Number.isFinite(Number(plot.nitrogen)) &&
                Number.isFinite(Number(plot.phosphorus)) &&
                Number.isFinite(Number(plot.potassium)) &&
                Number.isFinite(Number(plot.soil_ph))
            );
        });

        if (soilChart) {
            soilChart.destroy();
            soilChart = null;
        }

        if (plotsWithSoil.length === 0) {
            showCanvasMessage(
                soilCanvas,
                "Add a plot with soil nutrient values to view this chart."
            );

            return;
        }

        const labels = plotsWithSoil.map(
            (plot) => plot.name || `Plot #${plot.id}`
        );

        soilChart = new Chart(soilCanvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Nitrogen (N)",
                        data: plotsWithSoil.map(
                            (plot) => Number(plot.nitrogen)
                        ),
                        backgroundColor: "rgba(46, 125, 50, 0.7)",
                        borderColor: "rgba(46, 125, 50, 1)",
                        borderWidth: 1,
                        maxBarThickness: 35
                    },
                    {
                        label: "Phosphorus (P)",
                        data: plotsWithSoil.map(
                            (plot) => Number(plot.phosphorus)
                        ),
                        backgroundColor: "rgba(25, 118, 210, 0.7)",
                        borderColor: "rgba(25, 118, 210, 1)",
                        borderWidth: 1,
                        maxBarThickness: 35
                    },
                    {
                        label: "Potassium (K)",
                        data: plotsWithSoil.map(
                            (plot) => Number(plot.potassium)
                        ),
                        backgroundColor: "rgba(230, 126, 34, 0.7)",
                        borderColor: "rgba(230, 126, 34, 1)",
                        borderWidth: 1,
                        maxBarThickness: 35
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        position: "bottom",
                        labels: {
                            boxWidth: 14,
                            font: {
                                family: "Poppins"
                            }
                        }
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                const value = Number(context.parsed.y);

                                return `${context.dataset.label}: ` +
                                    `${value.toFixed(2)}`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: "Farm plots",
                            font: {
                                family: "Poppins"
                            }
                        },
                        ticks: {
                            font: {
                                family: "Poppins"
                            }
                        }
                    },
                    y: {
                        beginAtZero: true,
                        title: {
                            display: true,
                            text: "Nutrient value",
                            font: {
                                family: "Poppins"
                            }
                        },
                        ticks: {
                            font: {
                                family: "Poppins"
                            }
                        }
                    }
                }
            }
        });
    }

    function renderCropChart(recommendations) {
        const validRecommendations = recommendations.filter(
            (recommendation) => {
                const confidence = Number(recommendation.confidence);

                return (
                    typeof recommendation.recommended_crop === "string" &&
                    recommendation.recommended_crop.trim() &&
                    Number.isFinite(confidence) &&
                    confidence >= 0 &&
                    confidence <= 100
                );
            }
        );

        if (cropChart) {
            cropChart.destroy();
            cropChart = null;
        }

        if (validRecommendations.length === 0) {
            showCanvasMessage(
                cropCanvas,
                "Save a crop recommendation to view confidence trends."
            );

            return;
        }

        const recentRecommendations = validRecommendations
            .slice(0, 10)
            .reverse();

        const labels = recentRecommendations.map((recommendation) => {
            const crop = formatCropName(
                recommendation.recommended_crop
            );

            return crop.length > 18
                ? `${crop.slice(0, 15)}…`
                : crop;
        });

        cropChart = new Chart(cropCanvas, {
            type: "bar",
            data: {
                labels: labels,
                datasets: [
                    {
                        label: "Model confidence (%)",
                        data: recentRecommendations.map(
                            (recommendation) =>
                                Number(recommendation.confidence)
                        ),
                        backgroundColor: "rgba(76, 175, 80, 0.7)",
                        borderColor: "rgba(56, 142, 60, 1)",
                        borderWidth: 1,
                        maxBarThickness: 45
                    }
                ]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                plugins: {
                    legend: {
                        display: false
                    },
                    tooltip: {
                        callbacks: {
                            label: (context) => {
                                const value = Number(context.parsed.y);

                                return `Confidence: ${value.toFixed(2)}%`;
                            }
                        }
                    }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: "Saved recommendations",
                            font: {
                                family: "Poppins"
                            }
                        },
                        ticks: {
                            font: {
                                family: "Poppins"
                            },
                            maxRotation: 45,
                            minRotation: 0
                        }
                    },
                    y: {
                        beginAtZero: true,
                        max: 100,
                        title: {
                            display: true,
                            text: "Confidence (%)",
                            font: {
                                family: "Poppins"
                            }
                        },
                        ticks: {
                            font: {
                                family: "Poppins"
                            },
                            callback: (value) => `${value}%`
                        }
                    }
                }
            }
        });
    }

    function showCanvasMessage(canvas, message) {
        const context = canvas.getContext("2d");

        if (!context) {
            return;
        }

        const width = canvas.width;
        const height = canvas.height;

        context.clearRect(0, 0, width, height);
        context.fillStyle = "#6b7280";
        context.font = "14px Poppins, sans-serif";
        context.textAlign = "center";
        context.fillText(message, width / 2, height / 2);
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