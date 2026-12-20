let timelineChartInstance = null;
let distributionChartInstance = null;

const SHORT_MONTHS = [
    "Jan", "Feb", "Mar", "Apr", "May", "Jun",
    "Jul", "Aug", "Sep", "Oct", "Nov", "Dec",
];

function formatShortDate(isoDate) {
    const parts = isoDate.split("-");
    if (parts.length !== 3) {
        return isoDate;
    }
    const monthIdx = parseInt(parts[1], 10) - 1;
    const day = parseInt(parts[2], 10);
    return `${SHORT_MONTHS[monthIdx] || parts[1]} ${day}`;
}

function renderOverviewCharts() {
    const dataEl = document.getElementById("overview-charts-data");
    const timelineCanvas = document.getElementById("sentiment-timeline-chart");
    const distCanvas = document.getElementById("sentiment-distribution-chart");

    if (!dataEl || !timelineCanvas || !distCanvas || typeof Chart === "undefined") {
        return;
    }

    const data = JSON.parse(dataEl.textContent);
    const timeline = data.timeline || [];
    const dist = data.distribution || { positive: 0, neutral: 0, negative: 0 };

    if (timelineChartInstance) {
        timelineChartInstance.destroy();
        timelineChartInstance = null;
    }
    if (distributionChartInstance) {
        distributionChartInstance.destroy();
        distributionChartInstance = null;
    }

    const labels = timeline.map((point) => formatShortDate(point.date));
    const scores = timeline.map((point) => Number(point.avg_sentiment.toFixed(3)));
    const volumes = timeline.map((point) => point.count);
    const maxVolume = Math.max(...volumes, 1);

    const ctx = timelineCanvas.getContext("2d");
    const gradient = ctx.createLinearGradient(0, 0, 0, 260);
    gradient.addColorStop(0, "rgba(79, 70, 229, 0.16)");
    gradient.addColorStop(1, "rgba(79, 70, 229, 0.0)");

    timelineChartInstance = new Chart(timelineCanvas, {
        type: "line",
        data: {
            labels: labels,
            datasets: [
                {
                    type: "line",
                    label: "Sentiment",
                    data: scores,
                    borderColor: "#4F46E5",
                    backgroundColor: gradient,
                    fill: true,
                    borderWidth: 2.2,
                    pointRadius: 4.5,
                    pointHoverRadius: 6,
                    pointBackgroundColor: "#4F46E5",
                    pointBorderColor: "#FFFFFF",
                    pointBorderWidth: 2,
                    tension: 0.4,
                    yAxisID: "y",
                    order: 1,
                },
                {
                    type: "bar",
                    label: "Volume",
                    data: volumes,
                    backgroundColor: "rgba(203, 213, 225, 0.55)",
                    hoverBackgroundColor: "rgba(148, 163, 184, 0.7)",
                    borderRadius: 4,
                    barPercentage: 0.55,
                    categoryPercentage: 0.75,
                    yAxisID: "y1",
                    order: 2,
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            interaction: {
                mode: "index",
                intersect: false,
            },
            plugins: {
                legend: {
                    display: false,
                },
            },
            scales: {
                y: {
                    type: "linear",
                    position: "left",
                    min: -1,
                    max: 1,
                    ticks: {
                        stepSize: 0.5,
                        color: "#64748B",
                        font: { size: 11 },
                        callback: (value) => {
                            if (value > 0) return `+${value.toFixed(1)}`;
                            if (value === 0) return "0";
                            return value.toFixed(1);
                        },
                    },
                    border: {
                        display: false,
                    },
                    grid: {
                        color: "#F1F5F9",
                    },
                },
                y1: {
                    type: "linear",
                    position: "right",
                    display: false,
                    beginAtZero: true,
                    suggestedMax: maxVolume * 3.2,
                    grid: {
                        drawOnChartArea: false,
                    },
                },
                x: {
                    ticks: {
                        color: "#64748B",
                        font: { size: 11 },
                    },
                    border: {
                        display: false,
                    },
                    grid: {
                        color: "#F8FAFC",
                    },
                },
            },
        },
    });

    distributionChartInstance = new Chart(distCanvas, {
        type: "doughnut",
        data: {
            labels: ["Positive", "Neutral", "Negative"],
            datasets: [
                {
                    data: [dist.positive, dist.neutral, dist.negative],
                    backgroundColor: ["#10B981", "#94A3B8", "#E11D48"],
                    borderWidth: 2,
                    borderColor: "#FFFFFF",
                },
            ],
        },
        options: {
            responsive: true,
            maintainAspectRatio: false,
            cutout: "66%",
            plugins: {
                legend: {
                    display: false,
                },
            },
        },
    });
}

function scheduleRenderOverviewCharts() {
    requestAnimationFrame(() => {
        renderOverviewCharts();
    });
}

document.addEventListener("DOMContentLoaded", scheduleRenderOverviewCharts);
document.body.addEventListener("htmx:afterSettle", scheduleRenderOverviewCharts);
