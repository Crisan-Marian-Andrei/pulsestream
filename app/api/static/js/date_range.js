let dateRangePicker = null;

function formatIsoLocal(date) {
    const year = date.getFullYear();
    const month = String(date.getMonth() + 1).padStart(2, "0");
    const day = String(date.getDate()).padStart(2, "0");
    return `${year}-${month}-${day}`;
}

function initDateRangePicker() {
    const input = document.getElementById("filter-date-range");
    const fromInput = document.getElementById("filter-date-from");
    const toInput = document.getElementById("filter-date-to");
    const form = document.getElementById("filter-form");

    if (!input || !fromInput || !toInput || !form || typeof flatpickr === "undefined") {
        return;
    }

    dateRangePicker = flatpickr(input, {
        mode: "range",
        dateFormat: "M j",
        locale: {
            rangeSeparator: " \u2013 ",
        },
        onChange: function (selectedDates) {
            if (selectedDates.length === 2) {
                fromInput.value = formatIsoLocal(selectedDates[0]);
                toInput.value = formatIsoLocal(selectedDates[1]);
                form.dispatchEvent(new Event("change", { bubbles: true }));
            } else if (selectedDates.length === 0) {
                fromInput.value = "";
                toInput.value = "";
                form.dispatchEvent(new Event("change", { bubbles: true }));
            }
        },
    });
}

function resetFilterBar() {
    const form = document.getElementById("filter-form");
    const fromInput = document.getElementById("filter-date-from");
    const toInput = document.getElementById("filter-date-to");

    if (form) form.reset();
    if (fromInput) fromInput.value = "";
    if (toInput) toInput.value = "";
    if (dateRangePicker) dateRangePicker.clear(false);
}

document.addEventListener("DOMContentLoaded", initDateRangePicker);
