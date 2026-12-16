
// ==========================================
// 1. Get HTML Elements
// ==========================================

const fileInput = document.getElementById("file-input");
const browseButton = document.getElementById("browse-button");
const dropArea = document.getElementById("drop-area");

const selectedFileSection = document.getElementById("selected-file");
const fileNameElement = document.getElementById("file-name");
const fileSizeElement = document.getElementById("file-size");
const uploadButton = document.getElementById("upload-button");
const uploadMessage = document.getElementById("upload-message");

const datasetSection = document.getElementById("dataset-section");
const datasetName = document.getElementById("dataset-name");
const datasetType = document.getElementById("dataset-type");
const datasetDetails = document.getElementById("dataset-details");
const columnsContainer = document.getElementById("columns-container");
const previewContainer = document.getElementById("preview-container");
const previewMessage = document.getElementById("preview-message");
const previewCount = document.getElementById("preview-count");

const analyticsSection = document.getElementById("analytics-section");
const analyticsMessage = document.getElementById("analytics-message");

const totalRowsElement = document.getElementById("total-rows");
const totalColumnsElement = document.getElementById("total-columns");
const totalMissingElement = document.getElementById("total-missing");

const chatStatus = document.getElementById("chat-status");
const chatMessages = document.getElementById("chat-messages");
const chatForm = document.getElementById("chat-form");
const questionInput = document.getElementById("question-input");
const sendButton = document.getElementById("send-button");

const chatWelcomeTemplate =
    document.getElementById("chat-welcome-template");


// ==========================================
// 2. Global Variables
// ==========================================

const MAX_FILE_SIZE = 500 * 1024 * 1024;

const ALLOWED_EXTENSIONS = [
    ".csv", ".xlsx", ".xls", ".json", ".tsv", ".pdf"
];

let selectedFile = null;
let currentFileId = null;
let chartInstances = [];


// ==========================================
// 3. Read API Response
// ==========================================

async function readAPIResponse(response) {

    let data;

    try {
        data = await response.json();
    } catch {
        throw new Error("The server returned an invalid response.");
    }

    if (!response.ok) {
        let errorMessage = "Something went wrong.";

        if (typeof data.detail === "string") {
            errorMessage = data.detail;
        } else if (data.detail) {
            errorMessage = JSON.stringify(data.detail);
        }

        throw new Error(errorMessage);
    }

    return data;
}


// ==========================================
// 4. Browse and Select File
// ==========================================

browseButton.addEventListener("click", function () {
    fileInput.click();
});

fileInput.addEventListener("change", function () {
    if (fileInput.files.length > 0) {
        selectFile(fileInput.files[0]);
    }
});

function selectFile(file) {

    const extension =
        "." + file.name.split(".").pop().toLowerCase();

    selectedFile = null;
    selectedFileSection.style.display = "none";

    if (!ALLOWED_EXTENSIONS.includes(extension)) {
        fileInput.value = "";
        showUploadMessage(
            "Unsupported file format. Please select a supported file.",
            "error"
        );
        return;
    }

    if (file.size === 0) {
        fileInput.value = "";
        showUploadMessage("The selected file is empty.", "error");
        return;
    }

    if (file.size > MAX_FILE_SIZE) {
        fileInput.value = "";
        showUploadMessage(
            "File size exceeds the maximum allowed size of 500 MB.",
            "error"
        );
        return;
    }

    selectedFile = file;

    fileNameElement.textContent = file.name;
    fileSizeElement.textContent = formatFileSize(file.size);

    selectedFileSection.style.display = "flex";
    showUploadMessage("", "");
}


// ==========================================
// 5. Drag and Drop
// ==========================================

dropArea.addEventListener("dragover", function (event) {
    event.preventDefault();
    dropArea.classList.add("drag-over");
});

dropArea.addEventListener("dragleave", function () {
    dropArea.classList.remove("drag-over");
});

dropArea.addEventListener("drop", function (event) {
    event.preventDefault();
    dropArea.classList.remove("drag-over");

    if (event.dataTransfer.files.length > 0) {
        selectFile(event.dataTransfer.files[0]);
    }
});


// ==========================================
// 6. Upload Dataset
// ==========================================

uploadButton.addEventListener("click", async function () {

    if (!selectedFile) {
        showUploadMessage("Please select a file first.", "error");
        return;
    }

    const fileBeingUploaded = selectedFile;
    const formData = new FormData();

    formData.append("file", fileBeingUploaded);

    uploadButton.disabled = true;
    uploadButton.textContent = "Uploading...";

    showUploadMessage("Uploading and processing your file...", "");

    try {

        const response = await fetch("/upload_dataset", {
            method: "POST",
            body: formData
        });

        const data = await readAPIResponse(response);

        if (!data["File ID"]) {
            throw new Error("The server did not return a file ID.");
        }

        currentFileId = data["File ID"];

        displayDatasetInformation(data, fileBeingUploaded.name);

        const extension =
            "." + fileBeingUploaded.name.split(".").pop().toLowerCase();

        if (extension === ".pdf") {

            previewContainer.innerHTML = "";

            previewMessage.textContent =
                "Preview is not available for PDF documents.";

            previewCount.textContent = "PDF Document";

        } else {

            await loadDatasetPreview(currentFileId);

        }

        resetChatWelcome();

        questionInput.disabled = false;
        sendButton.disabled = false;

        setSuggestionButtonsEnabled(true);
        chatStatus.textContent = "Dataset Connected";

        destroyCharts();

        if (extension === ".pdf") {

            analyticsSection.style.display = "none";

        } else {

            analyticsSection.style.display = "block";
            await loadAnalytics(currentFileId);

        }

        showUploadMessage(
            "File uploaded and processed successfully!",
            "success"
        );

        selectedFile = null;
        fileInput.value = "";
        selectedFileSection.style.display = "none";

    } catch (error) {

        showUploadMessage(
            error.message || "File upload failed.",
            "error"
        );

    } finally {

        uploadButton.disabled = false;
        uploadButton.textContent = "Upload Dataset";

    }

});


// ==========================================
// 7. Display Dataset Information
// ==========================================

function displayDatasetInformation(data, originalFileName) {

    datasetSection.style.display = "block";
    datasetName.textContent = originalFileName;

    const extension =
        "." + originalFileName.split(".").pop().toLowerCase();

    datasetType.textContent = extension.toUpperCase() + " File";

    datasetDetails.innerHTML = "";
    columnsContainer.innerHTML = "";

    const isPDF = extension === ".pdf";

    const columns = Array.isArray(data.Columns)
        ? data.Columns
        : [];

    const fileSize = data["File Size (MB)"] !== undefined
        ? formatFileSize(Number(data["File Size (MB)"]) * 1024 * 1024)
        : "-";

    const details = [
        {
            label: "File Size",
            value: fileSize
        }
    ];

    if (isPDF) {

        details.push({
            label: "Chunks Stored",
            value: data["Chunks Stored"] !== undefined
                ? data["Chunks Stored"]
                : "-"
        });

        columnsContainer.textContent =
            "Column information is not available for this document.";

    } else if (columns.length > 0) {

        columns.forEach(function (column) {

            const columnTag = document.createElement("span");
            columnTag.className = "column-tag";
            columnTag.textContent = column;

            columnsContainer.appendChild(columnTag);

        });

    } else {

        columnsContainer.textContent =
            "Column information is not available for this dataset.";

    }

    details.forEach(function (item) {

        const detailBox = document.createElement("div");
        detailBox.className = "detail-item";

        const label = document.createElement("p");
        label.textContent = item.label;

        const value = document.createElement("h3");
        value.textContent = item.value;

        detailBox.appendChild(label);
        detailBox.appendChild(value);

        datasetDetails.appendChild(detailBox);

    });

}


// ==========================================
// 8. Dataset Preview
// ==========================================

async function loadDatasetPreview(fileId) {

    previewContainer.innerHTML = "";
    previewMessage.textContent = "Loading dataset preview...";
    previewCount.textContent = "Loading...";

    try {

        const response = await fetch(
            "/dataset_preview/" + encodeURIComponent(fileId)
        );

        const data = await readAPIResponse(response);

        if (!Array.isArray(data.columns) ||
            !Array.isArray(data.preview_rows)) {

            throw new Error("Invalid dataset preview response.");

        }

        previewCount.textContent =
            data.preview_rows.length + " Records";

        const table = document.createElement("table");
        table.className = "preview-table";

        const thead = document.createElement("thead");
        const headerRow = document.createElement("tr");

        data.columns.forEach(function (column) {

            const th = document.createElement("th");
            th.textContent = column;

            headerRow.appendChild(th);

        });

        thead.appendChild(headerRow);
        table.appendChild(thead);

        const tbody = document.createElement("tbody");

        data.preview_rows.forEach(function (row) {

            const tr = document.createElement("tr");

            data.columns.forEach(function (column) {

                const td = document.createElement("td");
                const value = row[column];

                td.textContent =
                    value === null || value === undefined
                        ? "—"
                        : String(value);

                tr.appendChild(td);

            });

            tbody.appendChild(tr);

        });

        table.appendChild(tbody);
        previewContainer.appendChild(table);

        previewMessage.textContent =
            "Showing the first " + data.preview_rows.length +
            " records of your dataset.";

        previewMessage.className =
            "message-area message-success";

        return data;

    } catch (error) {

        previewMessage.textContent =
            "Unable to load dataset preview: " + error.message;

        previewMessage.className =
            "message-area message-error";

        previewCount.textContent = "Unavailable";

        return null;

    }

}


// ==========================================
// 9. Load Analytics
// ==========================================

async function loadAnalytics(fileId) {

    analyticsMessage.textContent = "Loading analytics...";
    analyticsMessage.className = "message-area";

    try {

        const response = await fetch(
            "/analytics/" + encodeURIComponent(fileId)
        );

        const data = await readAPIResponse(response);

        totalRowsElement.textContent =
            Number(data.total_rows || 0).toLocaleString();

        totalColumnsElement.textContent =
            Number(data.total_columns || 0).toLocaleString();

        totalMissingElement.textContent =
            Number(data.total_missing_values || 0).toLocaleString();

        createDynamicCharts(data.charts || []);

        analyticsMessage.textContent = "Analytics loaded successfully.";
        analyticsMessage.className =
            "message-area message-success";

    } catch (error) {

        analyticsMessage.textContent =
            "Unable to load analytics: " + error.message;

        analyticsMessage.className =
            "message-area message-error";

    }

}


// ==========================================
// 10. Create Dynamic Charts
// ==========================================

function createDynamicCharts(charts) {

    const chartsContainer =
        document.querySelector(".charts-grid");

    if (!chartsContainer) {
        console.error("Charts container was not found.");
        return;
    }

    destroyCharts();
    chartsContainer.innerHTML = "";

    if (!Array.isArray(charts) || charts.length === 0) {

        chartsContainer.textContent =
            "No suitable charts could be generated for this dataset.";

        return;

    }

    charts.forEach(function (chartData, index) {

        const chartCard = document.createElement("div");
        chartCard.className = "content-card chart-card";

        const chartHeading = document.createElement("div");
        chartHeading.className = "chart-heading";

        const heading = document.createElement("h3");
        heading.textContent =
            chartData.title || "Dataset Visualization";

        const description = document.createElement("p");
        description.textContent =
            "Visual insights generated from your uploaded data.";

        chartHeading.appendChild(heading);
        chartHeading.appendChild(description);

        const chartContainer = document.createElement("div");
        chartContainer.className = "chart-container";

        const canvas = document.createElement("canvas");
        canvas.id = "dynamic-chart-" + index;

        chartContainer.appendChild(canvas);
        chartCard.appendChild(chartHeading);
        chartCard.appendChild(chartContainer);

        chartsContainer.appendChild(chartCard);

        createChart(canvas, chartData);

    });

}


// ==========================================
// 11. Create Individual Chart
// ==========================================

function createChart(canvas, chartData) {

    let chartType = chartData.type;

    const horizontal = chartType === "horizontalBar";

    if (horizontal) {
        chartType = "bar";
    }

    const labels = Array.isArray(chartData.labels)
        ? chartData.labels
        : [];

    const values = Array.isArray(chartData.values)
        ? chartData.values
        : [];

    const chartColors = [
        "#176B87", "#65B6C5", "#4A90A4", "#8CBFC9",
        "#315D78", "#A6D9BF", "#7A9EAD", "#B4CBD3"
    ];

    let chartConfiguration;

    if (chartType === "scatter") {

        chartConfiguration = {
            type: "scatter",
            data: {
                datasets: [{
                    label: chartData.y_label || "Values",
                    data: Array.isArray(chartData.points)
                        ? chartData.points
                        : [],
                    backgroundColor: "#176B87",
                    pointRadius: 4,
                    pointHoverRadius: 6
                }]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                layout: { padding: 8 },
                plugins: {
                    legend: { display: false }
                },
                scales: {
                    x: {
                        title: {
                            display: true,
                            text: chartData.x_label || "X",
                            color: "#526579"
                        },
                        grid: { display: false }
                    },
                    y: {
                        title: {
                            display: true,
                            text: chartData.y_label || "Y",
                            color: "#526579"
                        },
                        grid: { color: "#EDF2F6" }
                    }
                }
            }
        };

    } else {

        const isCircular =
            chartType === "pie" || chartType === "doughnut";

        const isLine = chartType === "line";

        const dataset = {
            label: chartData.title || "Dataset Values",
            data: values,
            backgroundColor: isCircular
                ? chartColors
                : isLine
                    ? "rgba(23, 107, 135, 0.12)"
                    : "#176B87",
            hoverBackgroundColor: isCircular
                ? chartColors
                : "#65B6C5",
            borderRadius: isCircular ? 0 : 5,
            maxBarThickness: 55
        };

        if (isLine) {

            dataset.borderColor = "#176B87";
            dataset.backgroundColor = "rgba(23, 107, 135, 0.12)";
            dataset.fill = true;
            dataset.tension = 0.3;
            dataset.pointRadius = 4;
            dataset.pointHoverRadius = 6;
            dataset.pointBackgroundColor = "#176B87";

        }

        chartConfiguration = {
            type: chartType,
            data: {
                labels: labels,
                datasets: [dataset]
            },
            options: {
                responsive: true,
                maintainAspectRatio: false,
                indexAxis: horizontal ? "y" : "x",
                layout: {
                    padding: {
                        top: 8,
                        right: 12,
                        bottom: 5,
                        left: 8
                    }
                },
                plugins: {
                    legend: {
                        display: isCircular,
                        position: "bottom",
                        labels: {
                            color: "#526579",
                            padding: 16,
                            usePointStyle: true,
                            boxWidth: 9
                        }
                    },
                    tooltip: {
                        backgroundColor: "#173B5E",
                        titleColor: "#FFFFFF",
                        bodyColor: "#FFFFFF",
                        padding: 11,
                        cornerRadius: 7
                    }
                },
                scales: isCircular ? {} : {
                    x: {
                        grid: { display: false },
                        ticks: {
                            color: "#718096",
                            maxRotation: 0,
                            autoSkip: true
                        }
                    },
                    y: {
                        beginAtZero: true,
                        grid: { color: "#EDF2F6" },
                        ticks: { color: "#718096" }
                    }
                }
            }
        };

    }

    try {

        const newChart = new Chart(canvas, chartConfiguration);
        chartInstances.push(newChart);

    } catch (error) {

        console.error("Chart creation error:", error);

    }

}


// ==========================================
// 12. Destroy Previous Charts
// ==========================================

function destroyCharts() {

    chartInstances.forEach(function (chart) {
        chart.destroy();
    });

    chartInstances = [];

}


// ==========================================
// 13. AI Assistant - Welcome Screen
// ==========================================

function resetChatWelcome() {

    if (!chatWelcomeTemplate) {
        console.error("Chat welcome template was not found.");
        return;
    }

    chatMessages.innerHTML = "";

    const welcomeContent =
        chatWelcomeTemplate.content.cloneNode(true);

    chatMessages.appendChild(welcomeContent);
    chatMessages.scrollTop = 0;

}

function setSuggestionButtonsEnabled(enabled) {

    const suggestionButtons =
        chatMessages.querySelectorAll(".suggestion-chip");

    suggestionButtons.forEach(function (button) {
        button.disabled = !enabled;
    });

}


// ==========================================
// 14. AI Assistant - Suggested Questions
// ==========================================

chatMessages.addEventListener("click", function (event) {

    const suggestionButton =
        event.target.closest(".suggestion-chip");

    if (!suggestionButton || suggestionButton.disabled) {
        return;
    }

    const question = suggestionButton.textContent.trim();

    if (!question || !currentFileId) {
        return;
    }

    questionInput.value = question;
    chatForm.requestSubmit();

});


// ==========================================
// 15. AI Assistant - Ask Question
// ==========================================

chatForm.addEventListener("submit", async function (event) {

    event.preventDefault();

    const question = questionInput.value.trim();

    if (!question) {
        return;
    }

    if (!currentFileId) {

        addMessage(
            "Please upload a dataset before asking questions.",
            "assistant"
        );

        return;

    }

    const welcomeMessage =
        chatMessages.querySelector(".chat-welcome");

    if (welcomeMessage) {
        welcomeMessage.remove();
    }

    addMessage(question, "user");
    questionInput.value = "";

    sendButton.disabled = true;
    questionInput.disabled = true;
    sendButton.textContent = "Thinking...";

    const loadingMessage = addMessage(
        "Analyzing your question...",
        "assistant"
    );

    try {

        const response = await fetch("/ask_question", {
            method: "POST",
            headers: {
                "Content-Type": "application/json"
            },
            body: JSON.stringify({
                question: question,
                file_id: currentFileId
            })
        });

        const data = await readAPIResponse(response);

        loadingMessage.remove();

        addMessage(
            data.Answer || "The assistant returned an empty response.",
            "assistant"
        );

    } catch (error) {

        loadingMessage.remove();
        addMessage("Error: " + error.message, "assistant");

    } finally {

        sendButton.disabled = false;
        questionInput.disabled = false;
        sendButton.textContent = "Send";
        questionInput.focus();

    }

});


// ==========================================
// 16. Add Chat Message
// ==========================================

function addMessage(message, sender) {

    const messageElement = document.createElement("div");

    messageElement.className =
        sender === "user"
            ? "chat-message user-message"
            : "chat-message assistant-message";

    const messageText = String(message);

    if (sender === "assistant" && window.marked && window.DOMPurify) {

        const formattedHTML = marked.parse(messageText, {
            gfm: true,
            breaks: true
        });

        messageElement.innerHTML =
            DOMPurify.sanitize(formattedHTML);

    } else {

        messageElement.textContent = messageText;

    }

    chatMessages.appendChild(messageElement);
    chatMessages.scrollTop = chatMessages.scrollHeight;

    return messageElement;

}


// ==========================================
// 17. Upload Status Message
// ==========================================

function showUploadMessage(message, type) {

    uploadMessage.textContent = message;
    uploadMessage.className = "message-area";

    if (type === "success") {
        uploadMessage.classList.add("message-success");
    }

    if (type === "error") {
        uploadMessage.classList.add("message-error");
    }

}


// ==========================================
// 18. Format File Size
// ==========================================

function formatFileSize(bytes) {

    if (bytes === undefined || bytes === null) {
        return "-";
    }

    const size = Number(bytes);

    if (!Number.isFinite(size) || size < 0) {
        return "-";
    }

    if (size === 0) {
        return "0 Bytes";
    }

    const units = ["Bytes", "KB", "MB", "GB"];

    const index = Math.min(
        Math.floor(Math.log(size) / Math.log(1024)),
        units.length - 1
    );

    return (
        (size / Math.pow(1024, index)).toFixed(2) +
        " " +
        units[index]
    );

}
