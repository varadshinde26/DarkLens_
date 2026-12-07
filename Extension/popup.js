// ============================================================
// DARKLENS POPUP.JS V4
// ============================================================
// Responsibilities:
// 1. Read active webpage directly using scripting API
// 2. Send page data to FastAPI
// 3. Display risk analysis
// 4. Highlight detections on webpage
// 5. Save scan history
// 6. Handle backend offline errors
// ============================================================


let darkLensScanTabId = null;
let darkLensScanUrl = null;

const API_URL =
    "http://127.0.0.1:8000/analyze";


// ============================================================
// DOM ELEMENTS
// ============================================================

const analyzeButton =
    document.getElementById(
        "analyzeButton"
    );

const loading =
    document.getElementById(
        "loading"
    );

const errorBox =
    document.getElementById(
        "errorBox"
    );

const errorTitle =
    document.getElementById(
        "errorTitle"
    );

const errorMessage =
    document.getElementById(
        "errorMessage"
    );

const websiteName =
    document.getElementById(
        "websiteName"
    );

const websiteUrl =
    document.getElementById(
        "websiteUrl"
    );

const riskCard =
    document.getElementById(
        "riskCard"
    );

const riskLevel =
    document.getElementById(
        "riskLevel"
    );

const riskScore =
    document.getElementById(
        "riskScore"
    );

const riskProgress =
    document.getElementById(
        "riskProgress"
    );

const totalDetections =
    document.getElementById(
        "totalDetections"
    );

const highConfidence =
    document.getElementById(
        "highConfidence"
    );

const patternSummary =
    document.getElementById(
        "patternSummary"
    );

const details =
    document.getElementById(
        "details"
    );

const clearHighlights =
    document.getElementById(
        "clearHighlights"
    );


// ============================================================
// GET ACTIVE TAB
// ============================================================

async function getActiveTab() {

    const tabs =
        await chrome.tabs.query({
            active: true,
            currentWindow: true
        });

    if (
        !tabs ||
        tabs.length === 0
    ) {
        throw new Error(
            "No active webpage found."
        );
    }

    return tabs[0];
}


// ============================================================
// CHECK WHETHER PAGE CAN BE ACCESSED
// ============================================================

function isRestrictedPage(
    url
) {

    if (!url) {
        return true;
    }

    const restrictedPrefixes = [
        "chrome://",
        "chrome-extension://",
        "edge://",
        "about:",
        "devtools://",
        "view-source:"
    ];

    return restrictedPrefixes.some(
        prefix =>
            url.startsWith(prefix)
    );
}


// ============================================================
// DIRECTLY READ WEBPAGE
// ============================================================
//
// IMPORTANT:
// We use chrome.scripting.executeScript here instead of
// depending on content.js for GET_PAGE_DATA.
//
// This removes the "Could not read webpage" communication
// problem.
//
// ============================================================

const ENGINE_FILES = [
    "engines/util.js",
    "engines/css_engine.js",
    "engines/dom_engine.js",
    "engines/behavior_engine.js",
    "engines/collector.js",
    "content.js"
];

async function readCollector(tabId) {
    const results = await chrome.scripting.executeScript({
        target: { tabId: tabId },
        func: () => (globalThis.DarkLens && globalThis.DarkLens.collector)
            ? globalThis.DarkLens.collector.collect()
            : null
    });
    return results && results[0] ? results[0].result : null;
}

async function getPageDataDirectly(tab) {
    if (!tab || !tab.id) {
        throw new Error("Could not identify the active webpage.");
    }
    if (isRestrictedPage(tab.url)) {
        throw new Error("Chrome does not allow DarkLens to analyze this page.");
    }

    // Use the content-script handler, which clears prior evidence overlays
    // BEFORE collecting text, DOM, CSS and behavior signals. The previous
    // direct executeScript collector bypassed that cleanup entirely.
    async function requestCleanCollection() {
        const response = await chrome.tabs.sendMessage(tab.id, {
            type: "GET_PAGE_DATA"
        });
        if (!response || response.success !== true || !response.data) {
            throw new Error(response?.error || "Page collection failed.");
        }
        return response.data;
    }

    try {
        let data;
        try {
            data = await requestCleanCollection();
        } catch (firstError) {
            // file:// pages and tabs opened before extension installation
            // may not have content scripts yet. Inject once, then use the
            // SAME cleanup-and-collect path as ordinary pages.
            const probe = await chrome.scripting.executeScript({
                target: { tabId: tab.id },
                func: () => !!(globalThis.DarkLens && globalThis.DarkLens.collector)
            });
            if (probe?.[0]?.result) {
                throw firstError; // Handler exists but failed: don't double-inject.
            }
            await chrome.scripting.executeScript({
                target: { tabId: tab.id },
                files: ENGINE_FILES
            });
            data = await requestCleanCollection();
        }
        if (!data || typeof data.text !== "string") {
            throw new Error("The webpage did not return readable content.");
        }
        return data;
    } catch (error) {
        console.error("DarkLens page extraction failed:", error);
        throw error;
    }
}

// ============================================================
// ENSURE CONTENT SCRIPT IS AVAILABLE
// ============================================================
//
// Used ONLY for highlighting.
//
// ============================================================

async function ensureContentScript(
    tabId
) {

    try {

        // ----------------------------------------------------
        // First try to communicate with existing content script.
        // ----------------------------------------------------

        await chrome.tabs.sendMessage(
            tabId,
            {
                type: "GET_PAGE_DATA"
            }
        );

        return true;

    } catch (firstError) {

        console.log(
            "DarkLens: content script not active. Injecting..."
        );

        // ----------------------------------------------------
        // Inject content.js.
        // ----------------------------------------------------

        try {

            await chrome.scripting.executeScript({

                target: {
                    tabId: tabId
                },

                files: ENGINE_FILES
            });

            // ------------------------------------------------
            // Give Chrome a moment to initialize it.
            // ------------------------------------------------

            await new Promise(
                resolve =>
                    setTimeout(
                        resolve,
                        150
                    )
            );

            return true;

        } catch (injectError) {

            console.error(
                "DarkLens content.js injection failed:",
                injectError
            );

            return false;
        }
    }
}


// ============================================================
// SEND MESSAGE TO CONTENT SCRIPT
// ============================================================

async function sendToPage(
    tabId,
    message
) {

    try {

        const response =
            await chrome.tabs.sendMessage(
                tabId,
                message
            );

        return response;

    } catch (error) {

        console.log(
            "DarkLens: content script unavailable. Attempting injection..."
        );

        // ----------------------------------------------------
        // Inject content script.
        // ----------------------------------------------------

        await chrome.scripting.executeScript({

            target: {
                tabId: tabId
            },

            files: ENGINE_FILES
        });

        // ----------------------------------------------------
        // Wait for initialization.
        // ----------------------------------------------------

        await new Promise(
            resolve =>
                setTimeout(
                    resolve,
                    150
                )
        );

        // ----------------------------------------------------
        // Retry message.
        // ----------------------------------------------------

        return await chrome.tabs.sendMessage(
            tabId,
            message
        );
    }
}


// ============================================================
// SHOW LOADING
// ============================================================

function showLoading() {

    if (loading) {

        loading.style.display =
            "flex";
    }

    if (analyzeButton) {

        analyzeButton.disabled =
            true;

        analyzeButton.style.opacity =
            "0.6";
    }
}


// ============================================================
// HIDE LOADING
// ============================================================

function hideLoading() {

    if (loading) {

        loading.style.display =
            "none";
    }

    if (analyzeButton) {

        analyzeButton.disabled =
            false;

        analyzeButton.style.opacity =
            "1";
    }
}


// ============================================================
// SHOW ERROR
// ============================================================

function showError(
    title,
    message
) {

    if (errorBox) {

        errorBox.classList.remove("hidden");
        errorBox.style.display =
            "block";
    }

    if (errorTitle) {

        errorTitle.textContent =
            title || "Analysis Error";
    }

    if (errorMessage) {

        errorMessage.textContent =
            message || "Unknown error.";
    }
}


// ============================================================
// HIDE ERROR
// ============================================================

function hideError() {

    if (errorBox) {

        errorBox.classList.add("hidden");
        errorBox.style.display =
            "none";
    }
}


// ============================================================
// FORMAT PATTERN
// ============================================================

function formatPattern(
    pattern
) {

    if (!pattern) {
        return "Unknown Pattern";
    }

    return String(pattern)
        .replace(
            /_/g,
            " "
        )
        .replace(
            /\b\w/g,
            char =>
                char.toUpperCase()
        );
}


// ============================================================
// GET RISK LEVEL
// ============================================================

function normalizeRiskLevel(level, score) {
    const numericScore = Number(score) || 0;
    const normalized = String(level || "").toUpperCase();
    if (["SAFE", "LOW", "MEDIUM", "HIGH"].includes(normalized)) {
        return normalized;
    }
    if (numericScore > 80) return "HIGH";
    if (numericScore > 50) return "MEDIUM";
    if (numericScore > 20) return "LOW";
    return "SAFE";
}

// ============================================================
// RISK COLOR CLASS
// ============================================================

function applyRiskClass(
    level
) {

    if (!riskCard) {
        return;
    }

    riskCard.classList.remove(
        "risk-safe",
        "risk-low",
        "risk-medium",
        "risk-high"
    );

    riskCard.classList.add(
        `risk-${level.toLowerCase()}`
    );
}


// ============================================================
// RECOMMENDATION
// ============================================================

function getRecommendation(
    pattern
) {

    const recommendations = {

        scarcity:
            "Take a moment to verify whether the limited-stock claim is genuine before purchasing.",

        urgency:
            "Avoid making a rushed decision. Check the offer and compare alternatives.",

        confirmshaming:
            "The rejection option uses negative wording. You can ignore the emotional framing.",

        preselection:
            "Check optional add-ons carefully and remove anything you did not intentionally select.",

        forced_action:
            "Check whether the requested action is genuinely required before continuing.",

        interface_interference:
            "Compare all available options instead of relying only on highlighted or recommended choices.",

        nagging:
            "You can ignore repeated requests that are unrelated to your current task."
    };

    return (
        recommendations[
            pattern
        ] ||
        "Review the highlighted element carefully before proceeding."
    );
}


// ============================================================
// UPDATE WEBSITE INFO
// ============================================================

function updateWebsiteInfo(
    page
) {

    if (!page) {
        return;
    }

    if (websiteName) {

        websiteName.textContent =
            page.title ||
            "Website";
    }

    if (websiteUrl) {

        websiteUrl.textContent =
            page.url ||
            "-";
    }
}


// ============================================================
// UPDATE RISK
// ============================================================

function updateRisk(
    result
) {

    if (!result) {
        return;
    }

    const score =
        Number(
            result.risk?.score
        ) || 0;

    const level =
        normalizeRiskLevel(
            result.risk?.level,
            score
        );

    if (riskLevel) {

        riskLevel.textContent =
            level;
    }

    if (riskScore) {

        riskScore.textContent =
            score.toFixed(1);
    }

    if (riskProgress) {

        riskProgress.style.width =
            `${Math.min(
                100,
                Math.max(
                    0,
                    score
                )
            )}%`;
    }

    applyRiskClass(
        level
    );
}


// ============================================================
// UPDATE DETECTION STATS
// ============================================================

function updateStats(
    detections
) {

    if (!Array.isArray(
        detections
    )) {

        detections = [];
    }

    const confirmed = detections.filter(
        detection => detection.status !== "possible"
    );
    const total = confirmed.length;
    const high = confirmed.filter(
        detection => Number(detection.confidence) >= 80
    ).length;

    if (totalDetections) {

        totalDetections.textContent =
            total;
    }

    if (highConfidence) {

        highConfidence.textContent =
            high;
    }
}


// ============================================================
// UPDATE PATTERN SUMMARY
// ============================================================

function updatePatternSummary(
    detections
) {

    if (!patternSummary) {
        return;
    }

    patternSummary.innerHTML =
        "";

    if (
        !detections ||
        detections.length === 0
    ) {

        patternSummary.innerHTML = `
            <div class="empty-state">
                🔎 No dark patterns detected.
            </div>
        `;

        return;
    }

    detections.forEach(
        detection => {

            const card =
                document.createElement(
                    "div"
                );

            card.className =
                "pattern-item";

            const name =
                formatPattern(
                    detection.pattern
                );

            const confidence =
                Number(
                    detection.confidence
                ) || 0;

            card.innerHTML = `
                <div>
                    <strong>${escapeHtml(name)}</strong>
                </div>

                <span>
                    ${confidence.toFixed(0)}%
                </span>
            `;

            patternSummary.appendChild(
                card
            );
        }
    );
}


// ============================================================
// UPDATE ANALYSIS DETAILS
// ============================================================

function showBackendWarnings(warnings, nlp) {
    const box = document.getElementById("details");
    if (!box) return;
    const notes = [];
    if (Array.isArray(warnings)) warnings.forEach(w => notes.push(String(w)));
    if (nlp && nlp.segments_classified === 0 && !notes.length) {
        notes.push("No text segments were classified (the page sent no readable text).");
    }
    if (!notes.length) return;
    const div = document.createElement("div");
    div.className = "detail-card";
    div.style.borderLeft = "4px solid #e8590c";
    const strong = document.createElement("strong");
    strong.textContent = "⚠️ Partial analysis";
    div.appendChild(strong);
    notes.forEach(n => {
        const p = document.createElement("p");
        p.textContent = n;          // textContent: never interpreted as HTML
        div.appendChild(p);
    });
    box.prepend(div);
}

function updateDetails(
    detections,
    fusion
) {

    if (!details) {
        return;
    }

    details.innerHTML =
        "";

    if (
        !detections ||
        detections.length === 0
    ) {

        details.innerHTML = `
            <div class="empty-state">
                💡 No dark patterns were detected on this page.
            </div>
        `;

        return;
    }

    detections.forEach(
        (
            detection,
            index
        ) => {

            const card =
                document.createElement(
                    "div"
                );

            card.className =
                "detection-card";

            const pattern =
                formatPattern(
                    detection.pattern
                );

            const confidence =
                Number(
                    detection.confidence
                ) || 0;

            const evidence = Array.isArray(detection.evidence) && detection.evidence.length
                ? detection.evidence
                : [detection.text, detection.matched_text, detection.keyword]
                    .filter(value => typeof value === "string" && value.trim());

            let evidenceHtml =
                "";

            if (
                evidence.length > 0
            ) {

                evidenceHtml = `
                    <div class="evidence">
                        <strong>Evidence:</strong>
                        <ul>
                            ${evidence
                                .map(
                                    item =>
                                        `<li><button type="button" class="darklens-evidence-link" data-detection-index="${index}" data-evidence-index="${evidence.indexOf(item)}" title="Find this evidence on the webpage">${escapeHtml(String(item))}</button></li>`
                                )
                                .join("")}
                        </ul>
                    </div>
                `;

            } else {

                evidenceHtml = `
                    <div class="evidence">
                        <strong>Evidence:</strong>
                        No specific evidence text returned.
                    </div>
                `;
            }

            const explanation =
                detection.explanation ||
                "No explanation available.";

            const recommendation =
                detection.recommendation ||
                getRecommendation(
                    detection.pattern
                );
            const moduleName = detection.module || "";
            const statusText =
                detection.status === "possible"
                    ? "Possible"
                    : "Detected";
            const supportText =
                Array.isArray(detection.supported_by) &&
                detection.supported_by.length
                    ? " + " + detection.supported_by.join(", ")
                    : "";

            card.innerHTML = `

                <div class="detection-header">

                    <div>
                        <strong>
                            ${index + 1}.
                            ${escapeHtml(pattern)}
                        </strong>
                        <div class="module-tag">
                            ${escapeHtml(statusText)} by
                            ${escapeHtml(moduleName + supportText)}
                        </div>
                    </div>

                    <span class="confidence-badge">
                        ${confidence.toFixed(1)}%
                    </span>

                </div>

                <div class="reason">

                    <strong>Reason:</strong>

                    ${escapeHtml(
                        explanation
                    )}

                </div>

                ${evidenceHtml}

                <div class="recommendation">

                    <strong>Recommendation:</strong>

                    ${escapeHtml(
                        recommendation
                    )}

                </div>

            `;

            details.appendChild(
                card
            );
        }
    );

    // --------------------------------------------------------
    // Fusion information
    // --------------------------------------------------------

    if (fusion) {

        const fusionCard =
            document.createElement(
                "div"
            );

        fusionCard.className =
            "fusion-card";

        const mods = fusion.modules || {};
        const rows = Object.keys(mods).map(name => {
            const m = mods[name];
            const pct = ((Number(m.score) || 0) * 100).toFixed(0);
            return `
            <div class="fusion-row">
                <span>${escapeHtml(name)} (w=${Number(m.weight).toFixed(2)})</span>
                <strong>${pct}% &middot; ${Number(m.confirmed) || 0} found</strong>
            </div>`;
        }).join("");
        const finalScore = Number(fusion.final_score) || 0;
        fusionCard.innerHTML = `
            <h4>
                🧠 Hybrid Analysis
            </h4>
            ${rows}
            <div class="fusion-row">
                <span>Final Risk Score</span>
                <strong>${finalScore.toFixed(1)} / 100</strong>
            </div>
        `;
        details.appendChild(
            fusionCard
        );
    }
}


// ============================================================
// ESCAPE HTML
// ============================================================

function escapeHtml(
    value
) {

    return String(
        value ?? ""
    )
        .replace(
            /&/g,
            "&amp;"
        )
        .replace(
            /</g,
            "&lt;"
        )
        .replace(
            />/g,
            "&gt;"
        )
        .replace(
            /"/g,
            "&quot;"
        )
        .replace(
            /'/g,
            "&#039;"
        );
}


// ============================================================
// SAVE SCAN HISTORY
// ============================================================

async function saveScan(
    page,
    result,
    detections
) {

    try {

        const score =
            Number(
                result.risk?.score
            ) || 0;

        const risk =
            normalizeRiskLevel(
                result.risk?.level,
                score
            );

        const patterns =
            detections
                .map(
                    detection =>
                        formatPattern(
                            detection.pattern
                        )
                )
                .join(
                    ", "
                );

        const scan = {

            url:
                page.url,

            date:
                new Date()
                    .toISOString(),

            risk:
                risk,

            score:
                Number(
                    score.toFixed(2)
                ),

            pattern:
                patterns || "None"
        };

        await chrome.storage.local.set({

            lastScan:
                scan
        });

        // ----------------------------------------------------
        // Keep scan history.
        // ----------------------------------------------------

        const stored =
            await chrome.storage.local.get(
                [
                    "scanHistory"
                ]
            );

        let history =
            Array.isArray(
                stored.scanHistory
            )
                ? stored.scanHistory
                : [];

        history.unshift(
            scan
        );

        history =
            history.slice(
                0,
                50
            );

        await chrome.storage.local.set({
            scanHistory:
                history
        });

        console.log(
            "DarkLens scan saved."
        );

    } catch (error) {

        console.error(
            "DarkLens history error:",
            error
        );
    }
}


// ============================================================
// ANALYZE PAGE
// ============================================================

async function analyzePage() {

    hideError();

    showLoading();

    try {

        // ----------------------------------------------------
        // Get active tab.
        // ----------------------------------------------------

        const tab =
            await getActiveTab();

        darkLensScanTabId = null;
        darkLensScanUrl = null;

        console.log(
            "DarkLens active tab:",
            tab
        );

        // ----------------------------------------------------
        // Read webpage DIRECTLY.
        // ----------------------------------------------------

        const page =
            await getPageDataDirectly(
                tab
            );

        console.log(
            "DarkLens extracted page:",
            page
        );

        updateWebsiteInfo(
            page
        );

        // ----------------------------------------------------
        // Validate extracted content.
        // ----------------------------------------------------

        if (
            !page ||
            typeof page.text !==
                "string"
        ) {

            throw new Error(
                "The webpage did not return readable content."
            );
        }

        // ----------------------------------------------------
        // Send to backend.
        // ----------------------------------------------------

        let response;

        try {

            response =
                await fetch(
                    API_URL,
                    {
                        method: "POST",

                        headers: {
                            "Content-Type":
                                "application/json"
                        },

                        body:
                            JSON.stringify({

                                page: page,

                                detections: []
                            })
                    }
                );

        } catch (
            networkError
        ) {

            console.error(
                "DarkLens backend connection error:",
                networkError
            );

            showError(
                "Backend Offline",
                "Please start the FastAPI server at http://127.0.0.1:8000"
            );

            return;
        }

        // ----------------------------------------------------
        // HTTP error.
        // ----------------------------------------------------

        if (!response.ok) {

            let backendMessage =
                "";

            try {

                const errorData =
                    await response.json();

                backendMessage =
                    errorData.detail
                    ? JSON.stringify(
                        errorData.detail
                    )
                    : "";

            } catch (
                ignored
            ) {
                // Ignore JSON parsing failure.
            }

            throw new Error(
                `Backend returned HTTP ${response.status}` +
                (
                    backendMessage
                        ? `: ${backendMessage}`
                        : ""
                )
            );
        }

        // ----------------------------------------------------
        // Parse result.
        // ----------------------------------------------------

        const result =
            await response.json();

        console.log(
            "DarkLens backend result:",
            result
        );

        if (
            !result ||
            result.success === false
        ) {

            throw new Error(
                "Backend returned an invalid analysis result."
            );
        }

        // ----------------------------------------------------
        // Extract detections.
        // ----------------------------------------------------

        const detections =
            Array.isArray(
                result.backend_analysis?.detections
            )
                ? result.backend_analysis.detections
                : [];

        // ----------------------------------------------------
        // Update dashboard.
        // ----------------------------------------------------

        updateRisk(
            result
        );

        updateStats(
            detections
        );

        updatePatternSummary(
            detections
        );

        updateDetails(
            detections,
            result.fusion
        );

        darkLensScanTabId = tab.id;
        darkLensScanUrl = tab.url;
        darkLensLastDetections = detections;

        showBackendWarnings(result.warnings, result.nlp);

        // ----------------------------------------------------
        // Highlight webpage.
        // ----------------------------------------------------

        try {

            const highlightResponse = await sendToPage(tab.id, {
                type: "HIGHLIGHT_DETECTIONS",
                detections: detections
            });
            if (!highlightResponse || highlightResponse.success !== true) {
                throw new Error(highlightResponse?.error || "Highlighting did not complete.");
            }

            console.log(
                "DarkLens highlights applied."
            );

        } catch (
            highlightError
        ) {

            console.warn(
                "DarkLens could not apply highlights:",
                highlightError
            );

            // Do NOT fail the complete analysis because
            // highlighting failed.
        }

        // ----------------------------------------------------
        // Save scan.
        // ----------------------------------------------------

        await saveScan(
            page,
            result,
            detections
        );

    } catch (
        error
    ) {

        console.error(
            "DarkLens analysis error:",
            error
        );

        showError(
            "Analysis Error",
            error.message ||
                "Could not analyze webpage."
        );

    } finally {

        hideLoading();
    }
}


// ============================================================
// CLEAR HIGHLIGHTS
// ============================================================

async function clearPageHighlights() {

    try {

        const tab =
            await getActiveTab();

        if (
            isRestrictedPage(
                tab.url
            )
        ) {
            return;
        }

        await sendToPage(
            tab.id,
            {
                type:
                    "CLEAR_HIGHLIGHTS"
            }
        );

    } catch (error) {

        console.warn(
            "DarkLens clear highlight error:",
            error
        );
    }
}


// ============================================================
// BUTTON EVENTS
// ============================================================

if (analyzeButton) {

    analyzeButton.addEventListener(
        "click",
        analyzePage
    );
}


if (clearHighlights) {

    clearHighlights.addEventListener(
        "click",
        clearPageHighlights
    );
}


// ============================================================
// INITIAL STATE
// ============================================================

hideLoading();

hideError();

console.log(
    "DarkLens popup loaded successfully."
);

// Clicking evidence locates the corresponding text or DOM element on the scanned tab.
// Never silently navigate to a different tab or a different page after a scan.
let darkLensLastDetections = [];
if (details) {
    details.addEventListener("click", async event => {
        const button = event.target.closest(".darklens-evidence-link");
        if (!button || !details.contains(button)) return;
        const detectionIndex = Number(button.dataset.detectionIndex);
        const evidenceIndex = Number(button.dataset.evidenceIndex);
        const detection = darkLensLastDetections[detectionIndex];
        const evidence = Array.isArray(detection?.evidence) && detection.evidence.length
            ? detection.evidence
            : [detection?.text, detection?.matched_text, detection?.keyword]
                .filter(value => typeof value === "string" && value.trim());
        const phrase = evidence?.[evidenceIndex];
        if (!detection || !phrase || darkLensScanTabId === null) return;
        button.disabled = true;
        try {
            const tab = await chrome.tabs.get(darkLensScanTabId);
            if (tab.url !== darkLensScanUrl) {
                throw new Error("The analyzed webpage has changed. Analyze it again.");
            }
            const response = await sendToPage(darkLensScanTabId, {
                type: "NAVIGATE_EVIDENCE",
                evidence: String(phrase),
                element_id: detection.element_id || null,
                pattern: detection.pattern || "dark_pattern",
                confidence: detection.confidence || 0
            });
            if (!response?.success) {
                throw new Error(response?.error || "Evidence not found on the webpage.");
            }
            await chrome.tabs.update(darkLensScanTabId, { active: true });
            if (typeof chrome.windows?.update === "function") {
                await chrome.windows.update(tab.windowId, { focused: true });
            }
        } catch (error) {
            showError("Evidence navigation", error.message || String(error));
        } finally {
            button.disabled = false;
        }
    });
}

