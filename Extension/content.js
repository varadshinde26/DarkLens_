// ============================================================
// DARKLENS CONTENT SCRIPT V3
// ============================================================
// Responsibilities:
// 1. Extract webpage information
// 2. Send page data to popup/backend
// 3. Highlight detected dark-pattern evidence
// 4. Show ONE tooltip at a time
// 5. Avoid overlapping highlights
// 6. Keep highlighting precise
// ============================================================


// ============================================================
// GLOBAL STATE
// ============================================================

if (globalThis.DarkLens && globalThis.DarkLens.collector && !globalThis.__darklensInit) {
    globalThis.__darklensInit = true;
    try { globalThis.DarkLens.collector.init(); } catch (e) { console.warn("DarkLens init failed:", e); }
}

let darkLensTooltip = null;
let highlightedElements = [];


// ============================================================
// PAGE DATA EXTRACTION
// ============================================================

function getPageData() {

    const body = document.body;

    if (!body) {
        return {
            url: window.location.href,
            title: document.title || "",
            text: "",
            buttons: 0,
            links: 0,
            forms: 0,
            inputs: 0,
            checkboxes: 0
        };
    }

    return {
        url: window.location.href,

        title: document.title || "",

        text: body.innerText || "",

        buttons: document.querySelectorAll(
            "button"
        ).length,

        links: document.querySelectorAll(
            "a"
        ).length,

        forms: document.querySelectorAll(
            "form"
        ).length,

        inputs: document.querySelectorAll(
            "input"
        ).length,

        checkboxes: document.querySelectorAll(
            'input[type="checkbox"]'
        ).length
    };
}


// ============================================================
// INJECT DARKLENS CSS
// ============================================================

function injectDarkLensStyles() {

    if (
        document.getElementById(
            "darklens-styles"
        )
    ) {
        return;
    }

    const style = document.createElement(
        "style"
    );

    style.id = "darklens-styles";

    style.textContent = `

        /* ====================================================
           DARKLENS HIGHLIGHT
           ==================================================== */

        .darklens-highlight {

            position: relative !important;

            background: #fff3a6 !important;

            border: 2px solid #ef4444 !important;

            border-radius: 6px !important;

            box-shadow:
                0 0 0 2px rgba(239, 68, 68, 0.12),
                0 2px 8px rgba(239, 68, 68, 0.18) !important;

            padding: 1px 3px !important;

            cursor: help !important;

            transition:
                background 0.15s ease,
                box-shadow 0.15s ease,
                transform 0.15s ease !important;

            z-index: 2147483640 !important;
        }


        .darklens-highlight:hover {

            background: #ffe66d !important;

            box-shadow:
                0 0 0 3px rgba(239, 68, 68, 0.16),
                0 4px 14px rgba(239, 68, 68, 0.25) !important;

        }


        /* ====================================================
           SINGLE GLOBAL TOOLTIP
           ==================================================== */

        #darklens-tooltip {

            position: fixed !important;

            display: none;

            width: max-content;

            max-width: 280px;

            min-width: 190px;

            padding: 12px 14px;

            background: #111827 !important;

            color: #ffffff !important;

            border-radius: 10px !important;

            box-shadow:
                0 10px 30px rgba(0, 0, 0, 0.30) !important;

            font-family:
                Arial,
                Helvetica,
                sans-serif !important;

            font-size: 13px !important;

            line-height: 1.4 !important;

            z-index: 2147483647 !important;

            pointer-events: none !important;

            box-sizing: border-box !important;

            opacity: 0;

            transition:
                opacity 0.12s ease,
                transform 0.12s ease !important;

            transform: translateY(4px);

        }


        #darklens-tooltip.visible {

            display: block;

            opacity: 1;

            transform: translateY(0);

        }


        #darklens-tooltip .darklens-tooltip-header {

            display: flex;

            align-items: center;

            gap: 7px;

            font-size: 15px;

            font-weight: 700;

            margin-bottom: 6px;

            color: #ffffff !important;

        }


        #darklens-tooltip .darklens-tooltip-pattern {

            font-size: 14px;

            font-weight: 700;

            color: #facc15 !important;

            margin-bottom: 3px;

        }


        #darklens-tooltip .darklens-tooltip-confidence {

            color: #ffffff !important;

            font-size: 12px;

        }


        #darklens-tooltip .darklens-tooltip-confidence strong {

            color: #4ade80 !important;

        }


        #darklens-tooltip .darklens-tooltip-arrow {

            position: absolute;

            width: 10px;

            height: 10px;

            background: #111827 !important;

            transform: rotate(45deg);

        }

    `;

    document.head.appendChild(
        style
    );
}


// ============================================================
// CREATE SINGLE TOOLTIP
// ============================================================

function createTooltip() {

    if (
        document.getElementById(
            "darklens-tooltip"
        )
    ) {

        darkLensTooltip =
            document.getElementById(
                "darklens-tooltip"
            );

        return;
    }

    darkLensTooltip =
        document.createElement(
            "div"
        );

    darkLensTooltip.id =
        "darklens-tooltip";

    darkLensTooltip.innerHTML = `

        <div class="darklens-tooltip-header">
            🔍 DarkLens
        </div>

        <div
            class="darklens-tooltip-pattern"
            id="darklens-tooltip-pattern"
        ></div>

        <div
            class="darklens-tooltip-confidence"
            id="darklens-tooltip-confidence"
        ></div>

        <div
            class="darklens-tooltip-arrow"
            id="darklens-tooltip-arrow"
        ></div>
    `;

    document.body.appendChild(
        darkLensTooltip
    );
}


// ============================================================
// REMOVE ALL HIGHLIGHTS
// ============================================================

function clearHighlights() {
    document.querySelectorAll("[data-darklens-flag]").forEach(el => {
        el.removeAttribute("data-darklens-flag");
        el.removeAttribute("data-darklens-pattern");
    });


    // --------------------------------------------------------
    // Restore highlighted text nodes.
    // --------------------------------------------------------

    const highlights =
        document.querySelectorAll(
            ".darklens-highlight"
        );

    highlights.forEach(
        (element) => {

            const parent =
                element.parentNode;

            if (!parent) {
                return;
            }

            while (
                element.firstChild
            ) {

                parent.insertBefore(
                    element.firstChild,
                    element
                );
            }

            parent.removeChild(
                element
            );

            parent.normalize();
        }
    );

    highlightedElements = [];

    // --------------------------------------------------------
    // Hide tooltip.
    // --------------------------------------------------------

    hideTooltip();
}


// ============================================================
// HIDE TOOLTIP
// ============================================================

function hideTooltip() {

    if (!darkLensTooltip) {
        return;
    }

    darkLensTooltip.classList.remove(
        "visible"
    );

    darkLensTooltip.style.display =
        "none";
}


// ============================================================
// SHOW TOOLTIP
// ============================================================

function showTooltip(
    element,
    pattern,
    confidence
) {

    if (!darkLensTooltip) {
        createTooltip();
    }

    const patternElement =
        document.getElementById(
            "darklens-tooltip-pattern"
        );

    const confidenceElement =
        document.getElementById(
            "darklens-tooltip-confidence"
        );

    const arrow =
        document.getElementById(
            "darklens-tooltip-arrow"
        );

    if (
        !patternElement ||
        !confidenceElement
    ) {
        return;
    }

    // --------------------------------------------------------
    // Format pattern name.
    // --------------------------------------------------------

    const formattedPattern =
        formatPatternName(
            pattern
        );

    // --------------------------------------------------------
    // Confidence.
    // --------------------------------------------------------

    let confidenceNumber =
        Number(confidence);

    if (
        Number.isNaN(
            confidenceNumber
        )
    ) {

        confidenceNumber = 0;
    }

    confidenceNumber =
        Math.max(
            0,
            Math.min(
                100,
                confidenceNumber
            )
        );

    // --------------------------------------------------------
    // Tooltip content.
    // --------------------------------------------------------

    patternElement.textContent =
        `${formattedPattern} Detected`;

    confidenceElement.innerHTML =
        `Confidence: <strong>${confidenceNumber.toFixed(1)}%</strong>`;

    // --------------------------------------------------------
    // Get element position.
    // --------------------------------------------------------

    const rect =
        element.getBoundingClientRect();

    const tooltipWidth =
        250;

    const tooltipHeight =
        90;

    const margin =
        10;

    let left =
        rect.left +
        (rect.width / 2) -
        (tooltipWidth / 2);

    let top =
        rect.top -
        tooltipHeight -
        margin;

    // --------------------------------------------------------
    // Keep tooltip inside viewport.
    // --------------------------------------------------------

    if (
        left < margin
    ) {

        left = margin;
    }

    if (
        left + tooltipWidth >
        window.innerWidth - margin
    ) {

        left =
            window.innerWidth -
            tooltipWidth -
            margin;
    }

    // --------------------------------------------------------
    // If there isn't enough room above,
    // place tooltip below.
    // --------------------------------------------------------

    let arrowTop =
        "auto";

    if (
        top < margin
    ) {

        top =
            rect.bottom +
            margin;

        arrowTop =
            "-5px";

        arrow.style.top =
            arrowTop;

        arrow.style.bottom =
            "auto";

        arrow.style.left =
            "50%";

    } else {

        arrow.style.bottom =
            "-5px";

        arrow.style.top =
            "auto";

        arrow.style.left =
            "50%";
    }

    darkLensTooltip.style.width =
        `${tooltipWidth}px`;

    darkLensTooltip.style.left =
        `${left}px`;

    darkLensTooltip.style.top =
        `${top}px`;

    darkLensTooltip.style.display =
        "block";

    requestAnimationFrame(
        () => {

            darkLensTooltip.classList.add(
                "visible"
            );
        }
    );
}


// ============================================================
// FORMAT PATTERN NAME
// ============================================================

function formatPatternName(
    pattern
) {

    if (!pattern) {
        return "Dark Pattern";
    }

    return String(pattern)
        .replace(
            /_/g,
            " "
        )
        .replace(
            /\b\w/g,
            (char) =>
                char.toUpperCase()
        );
}


// ============================================================
// GET CONFIDENCE
// ============================================================

function getConfidence(
    detection
) {

    if (!detection) {
        return 0;
    }

    const value =
        Number(
            detection.confidence
        );

    if (
        Number.isNaN(value)
    ) {
        return 0;
    }

    return Math.max(
        0,
        Math.min(
            100,
            value
        )
    );
}


// ============================================================
// GET EVIDENCE
// ============================================================

function getEvidence(
    detection
) {

    if (!detection) {
        return [];
    }

    let evidence = [];

    // --------------------------------------------------------
    // Preferred field.
    // --------------------------------------------------------

    if (
        Array.isArray(
            detection.evidence
        )
    ) {

        evidence =
            detection.evidence;
    }

    // --------------------------------------------------------
    // Fallback fields.
    // --------------------------------------------------------

    if (
        evidence.length === 0 &&
        detection.text
    ) {

        evidence = [
            detection.text
        ];
    }

    if (
        evidence.length === 0 &&
        detection.matched_text
    ) {

        evidence = [
            detection.matched_text
        ];
    }

    if (
        evidence.length === 0 &&
        detection.keyword
    ) {

        evidence = [
            detection.keyword
        ];
    }

    // --------------------------------------------------------
    // Clean evidence.
    // --------------------------------------------------------

    return evidence
        .filter(
            item =>
                item !== null &&
                item !== undefined
        )
        .map(
            item =>
                String(item).trim()
        )
        .filter(
            item =>
                item.length > 0
        );
}


// ============================================================
// CHECK WHETHER ELEMENT SHOULD BE IGNORED
// ============================================================

function shouldIgnoreElement(
    element
) {

    if (!element) {
        return true;
    }

    const tag =
        element.tagName
            ? element.tagName.toLowerCase()
            : "";

    const ignoredTags = [
        "script",
        "style",
        "noscript",
        "svg",
        "path",
        "iframe",
        "textarea",
        "select",
        "option"
    ];

    if (
        ignoredTags.includes(
            tag
        )
    ) {
        return true;
    }

    if (
        element.closest(
            "#darklens-tooltip"
        )
    ) {
        return true;
    }

    if (
        element.closest(
            ".darklens-highlight"
        )
    ) {
        return true;
    }

    return false;
}


// ============================================================
// CHECK VISIBLE ELEMENT
// ============================================================

function isVisibleElement(
    element
) {

    if (!element) {
        return false;
    }

    const style =
        window.getComputedStyle(
            element
        );

    if (
        style.display === "none" ||
        style.visibility === "hidden" ||
        style.opacity === "0"
    ) {
        return false;
    }

    const rect =
        element.getBoundingClientRect();

    return (
        rect.width > 0 &&
        rect.height > 0
    );
}


// ============================================================
// FIND TEXT NODES
// ============================================================

function getTextNodes() {

    const nodes = [];

    if (!document.body) {
        return nodes;
    }

    const walker =
        document.createTreeWalker(
            document.body,
            NodeFilter.SHOW_TEXT,
            {
                acceptNode: function(
                    node
                ) {

                    if (
                        !node.nodeValue ||
                        !node.nodeValue.trim()
                    ) {

                        return NodeFilter.FILTER_REJECT;
                    }

                    const parent =
                        node.parentElement;

                    if (
                        !parent
                    ) {

                        return NodeFilter.FILTER_REJECT;
                    }

                    if (
                        shouldIgnoreElement(
                            parent
                        )
                    ) {

                        return NodeFilter.FILTER_REJECT;
                    }

                    if (
                        !isVisibleElement(
                            parent
                        )
                    ) {

                        return NodeFilter.FILTER_REJECT;
                    }

                    return NodeFilter.FILTER_ACCEPT;
                }
            }
        );

    let node;

    while (
        node =
            walker.nextNode()
    ) {

        nodes.push(
            node
        );
    }

    return nodes;
}


// ============================================================
// NORMALIZE FOR MATCHING
// ============================================================

function normalizeForMatch(
    text
) {

    return String(
        text || ""
    )
        .replace(
            /\s+/g,
            " "
        )
        .trim()
        .toLowerCase();
}


// ============================================================
// ESCAPE REGEX
// ============================================================

function escapeRegExp(
    value
) {

    return String(
        value
    ).replace(
        /[.*+?^${}()|[\]\\]/g,
        "\\$&"
    );
}


// ============================================================
// FIND ALL MATCHES IN TEXT NODE
// ============================================================

function findMatchesInNode(
    text,
    evidence
) {

    const results = [];

    if (
        !text ||
        !evidence
    ) {
        return results;
    }

    const normalizedEvidence =
        String(evidence)
            .replace(
                /\s+/g,
                " "
            )
            .trim();

    if (
        !normalizedEvidence
    ) {
        return results;
    }

    // --------------------------------------------------------
    // Exact whitespace-tolerant matching.
    //
    // "Offer ends in 05:32"
    // will match even if DOM has multiple spaces.
    // --------------------------------------------------------

    const parts =
        normalizedEvidence
            .split(/\s+/)
            .map(
                escapeRegExp
            );

    if (
        parts.length === 0
    ) {
        return results;
    }

    const pattern =
        parts.join(
            "\\s+"
        );

    const regex =
        new RegExp(
            pattern,
            "gi"
        );

    let match;

    while (
        match =
            regex.exec(text)
    ) {

        results.push({
            start: match.index,
            end:
                match.index +
                match[0].length
        });

        if (
            match.index ===
            regex.lastIndex
        ) {

            regex.lastIndex++;
        }
    }

    return results;
}


// ============================================================
// CHECK OVERLAPPING RANGE
// ============================================================

function rangesOverlap(
    first,
    second
) {

    return (
        first.start < second.end &&
        second.start < first.end
    );
}


// ============================================================
// SELECT BEST MATCHES
// ============================================================

function selectBestMatches(
    text,
    candidates
) {

    if (
        !candidates ||
        candidates.length === 0
    ) {
        return [];
    }

    // --------------------------------------------------------
    // Remove duplicates.
    // --------------------------------------------------------

    const unique = [];

    candidates.forEach(
        candidate => {

            const duplicate =
                unique.some(
                    existing =>
                        existing.start ===
                            candidate.start &&
                        existing.end ===
                            candidate.end
                );

            if (!duplicate) {

                unique.push(
                    candidate
                );
            }
        }
    );

    // --------------------------------------------------------
    // Longer matches have priority.
    // This prevents "premium" from winning over
    // "Add Premium Protection for ₹499".
    // --------------------------------------------------------

    unique.sort(
        (a, b) => {

            const lengthA =
                a.end -
                a.start;

            const lengthB =
                b.end -
                b.start;

            return (
                lengthB -
                lengthA
            );
        }
    );

    const selected = [];

    unique.forEach(
        candidate => {

            const overlap =
                selected.some(
                    existing =>
                        rangesOverlap(
                            existing,
                            candidate
                        )
                );

            if (!overlap) {

                selected.push(
                    candidate
                );
            }
        }
    );

    selected.sort(
        (a, b) =>
            a.start -
            b.start
    );

    return selected;
}


// ============================================================
// CREATE HIGHLIGHT FOR TEXT NODE
// ============================================================

function highlightTextNode(node, matches, metadata) {
    if (!node || !node.parentNode || !matches.length) return;
    const text = node.nodeValue || "";
    const fragment = document.createDocumentFragment();
    let cursor = 0;
    // Build all non-overlapping spans in one pass. The previous implementation
    // broke after the first match, leaving repeated evidence unhighlighted.
    for (const match of matches) {
        if (match.start < cursor || match.end > text.length) continue;
        if (match.start > cursor) fragment.appendChild(document.createTextNode(text.slice(cursor, match.start)));
        const span = document.createElement("span");
        span.className = "darklens-highlight";
        span.textContent = text.slice(match.start, match.end);
        span.dataset.darklensPattern = metadata.pattern;
        span.dataset.darklensConfidence = String(metadata.confidence);
        span.addEventListener("mouseenter", () => showTooltip(span, metadata.pattern, metadata.confidence));
        span.addEventListener("mouseleave", hideTooltip);
        fragment.appendChild(span);
        cursor = match.end;
    }
    if (cursor < text.length) fragment.appendChild(document.createTextNode(text.slice(cursor)));
    node.parentNode.replaceChild(fragment, node);
}

// If the evidence is split among nested elements, a single text node cannot
// contain the complete phrase. Outline the smallest visible element whose
// combined text contains the phrase, without rewriting interactive page DOM.
function highlightNestedEvidence(phrase, pattern, confidence) {
    const wanted = normalizeForMatch(phrase);
    if (!wanted || wanted.length < 4) return 0;
    const candidates = [];
    const walker = document.createTreeWalker(document.body, NodeFilter.SHOW_ELEMENT);
    let el;
    while ((el = walker.nextNode())) {
        if (shouldIgnoreElement(el) || !isVisibleElement(el)) continue;
        const tag = el.tagName.toLowerCase();
        if (["html", "body", "script", "style", "svg", "iframe"].includes(tag)) continue;
        const actual = normalizeForMatch(el.textContent);
        if (!actual.includes(wanted) || actual.length > Math.max(350, wanted.length * 4)) continue;
        // Prefer the innermost element; don't outline large containing sections.
        const hasMatchingChild = [...el.children].some(child =>
            normalizeForMatch(child.textContent).includes(wanted));
        if (!hasMatchingChild) candidates.push(el);
    }
    if (!candidates.length) return 0;
    injectElementStyles();
    for (const el of candidates) {
        el.setAttribute("data-darklens-flag", "1");
        el.setAttribute("data-darklens-pattern", pattern);
        el.addEventListener("mouseenter", () => showTooltip(el, pattern, confidence), {once:false});
        el.addEventListener("mouseleave", hideTooltip);
    }
    return candidates.length;
}

// ============================================================
// HIGHLIGHT ONE EVIDENCE PHRASE
// ============================================================

function highlightEvidence(
    evidence,
    pattern,
    confidence
) {

    if (
        !evidence ||
        !String(evidence).trim()
    ) {
        return 0;
    }

    const phrase =
        String(evidence).trim();

    const textNodes =
        getTextNodes();

    let highlightedCount = 0;

    // --------------------------------------------------------
    // We process text nodes one at a time.
    // --------------------------------------------------------

    for (
        const node of textNodes
    ) {

        if (
            !node.parentNode
        ) {
            continue;
        }

        // Node may have been converted into a highlight
        // during an earlier operation.
        if (
            node.parentElement &&
            node.parentElement.classList.contains(
                "darklens-highlight"
            )
        ) {
            continue;
        }

        const matches =
            findMatchesInNode(
                node.nodeValue,
                phrase
            );

        if (
            matches.length === 0
        ) {
            continue;
        }

        const selected =
            selectBestMatches(
                node.nodeValue,
                matches
            );

        if (
            selected.length === 0
        ) {
            continue;
        }

        highlightTextNode(
            node,
            selected,
            {
                pattern,
                confidence
            }
        );

        highlightedCount +=
            selected.length;
    }

    if (highlightedCount === 0) {
        highlightedCount = highlightNestedEvidence(phrase, pattern, confidence);
    }
    return highlightedCount;
}


// ============================================================
// HIGHLIGHT DETECTIONS
// ============================================================

function injectElementStyles() {
    if (document.getElementById("darklens-el-styles")) return;
    const style = document.createElement("style");
    style.id = "darklens-el-styles";
    style.textContent =
        "[data-darklens-flag]{outline:3px solid #e8590c !important;outline-offset:2px !important;" +
        "box-shadow:0 0 0 4px rgba(232,89,12,.25) !important;border-radius:4px;}";
    (document.head || document.documentElement).appendChild(style);
}

function highlightElementById(elementId, pattern, confidence) {
    if (!elementId) return false;
    const el = document.querySelector('[data-dl-id="' + CSS.escape(elementId) + '"]');
    if (!el) return false;
    injectElementStyles();
    el.setAttribute("data-darklens-flag", "1");
    el.setAttribute("data-darklens-pattern", pattern);
    el.addEventListener("mouseenter", () => showTooltip(el, pattern, confidence));
    el.addEventListener("mouseleave", () => hideTooltip());
    return true;
}

function highlightDetections(
    detections
) {
    detections = (Array.isArray(detections) ? detections : []).filter(Boolean);
    clearHighlights();

    if (
        !Array.isArray(
            detections
        ) ||
        detections.length === 0
    ) {
        return;
    }

    injectDarkLensStyles();

    createTooltip();

    // --------------------------------------------------------
    // Sort detections by confidence.
    //
    // Higher confidence evidence gets highlighted first.
    // --------------------------------------------------------

    const sortedDetections =
        [...detections].sort(
            (a, b) =>
                getConfidence(b) -
                getConfidence(a)
        );

    // --------------------------------------------------------
    // Track phrases already highlighted.
    // --------------------------------------------------------

    const highlightedPhrases =
        new Set();

    // --------------------------------------------------------
    // Process detections.
    // --------------------------------------------------------

    sortedDetections.forEach(
        detection => {

            const pattern =
                detection.pattern ||
                "dark_pattern";

            const confidence =
                getConfidence(
                    detection
                );

            const evidence =
                getEvidence(
                    detection
                );
            if (detection.element_id && detection.module !== "NLP") {
                highlightElementById(detection.element_id, pattern, confidence);
            }

            evidence.forEach(
                phrase => {

                    const normalized =
                        normalizeForMatch(
                            phrase
                        );

                    if (
                        !normalized
                    ) {
                        return;
                    }

                    // ------------------------------------------------
                    // Don't repeatedly highlight identical evidence.
                    // ------------------------------------------------

                    if (
                        highlightedPhrases.has(
                            normalized
                        )
                    ) {
                        return;
                    }

                    const count =
                        highlightEvidence(
                            phrase,
                            pattern,
                            confidence
                        );

                    if (
                        count > 0
                    ) {

                        highlightedPhrases.add(
                            normalized
                        );
                    }
                }
            );
        }
    );
}


// ============================================================
// MESSAGE HANDLER
// ============================================================

// ============================================================
// MESSAGE HANDLER
// ============================================================


// Locate a specific piece of evidence, preferring the precise highlighted text.
function navigateToDarkLensEvidence(message) {
    const phrase = String(message.evidence || "").trim();
    const elementId = message.element_id;
    const normalized = normalizeForMatch(phrase);
    let target = null;

    if (normalized) {
        // Prefer an existing highlight containing this evidence; exact text first.
        const highlights = [...document.querySelectorAll(".darklens-highlight")];
        target = highlights.find(el => normalizeForMatch(el.textContent) === normalized) ||
            highlights.find(el => normalizeForMatch(el.textContent).includes(normalized));
    }
    if (!target && elementId) {
        target = document.querySelector('[data-dl-id="' + CSS.escape(String(elementId)) + '"]');
    }
    if (!target && phrase) {
        // Recover from a missing highlight (e.g., a page changed after analysis).
        const pattern = message.pattern || "dark_pattern";
        const confidence = Number(message.confidence) || 0;
        highlightEvidence(phrase, pattern, confidence);
        const highlights = [...document.querySelectorAll(".darklens-highlight")];
        target = highlights.find(el => normalizeForMatch(el.textContent) === normalized) ||
            highlights.find(el => normalizeForMatch(el.textContent).includes(normalized));
    }
    if (!target) return { success: false, error: "This evidence could not be located in the visible webpage text or tagged elements." };

    target.scrollIntoView({ behavior: "smooth", block: "center", inline: "nearest" });
    target.classList.add("darklens-evidence-focus");
    // Clear the temporary focus without removing persistent analysis highlights.
    setTimeout(() => target.classList.remove("darklens-evidence-focus"), 2500);
    return { success: true };
}

chrome.runtime.onMessage.addListener(
    function (message, sender, sendResponse) {

        // ========================================================
        // GET PAGE DATA
        // ========================================================

        if (
            message &&
            message.type === "GET_PAGE_DATA"
        ) {

            try {
                // Previous analysis highlights are presentation-only. Remove them
                // before collecting so marked webpage elements are not skipped by
                // DarkLens.isOurs() and CSS/DOM measurements use original styles.
                clearHighlights();

                const data =
                    (globalThis.DarkLens && globalThis.DarkLens.collector)
                        ? globalThis.DarkLens.collector.collect()
                        : getPageData();

                console.log(
                    "DarkLens: Page data extracted",
                    data
                );

                sendResponse({
                    success: true,
                    data: data
                });

            } catch (error) {

                console.error(
                    "DarkLens GET_PAGE_DATA error:",
                    error
                );

                sendResponse({
                    success: false,
                    error: error.message
                });
            }

            return true;
        }


        // ========================================================
        // HIGHLIGHT DETECTIONS
        // ========================================================

        if (
            message &&
            message.type === "HIGHLIGHT_DETECTIONS"
        ) {

            try {

                highlightDetections(
                    Array.isArray(
                        message.detections
                    )
                        ? message.detections
                        : []
                );

                sendResponse({
                    success: true
                });

            } catch (error) {

                console.error(
                    "DarkLens highlighting error:",
                    error
                );

                sendResponse({
                    success: false,
                    error: error.message
                });
            }

            return true;
        }


        // ========================================================
        // NAVIGATE TO ONE EVIDENCE
        // ========================================================
        if (message && message.type === "NAVIGATE_EVIDENCE") {
            try {
                sendResponse(navigateToDarkLensEvidence(message));
            } catch (error) {
                sendResponse({ success: false, error: error.message });
            }
            return true;
        }

        // ========================================================
        // CLEAR HIGHLIGHTS
        // ========================================================

        if (
            message &&
            message.type === "CLEAR_HIGHLIGHTS"
        ) {

            try {

                clearHighlights();

                sendResponse({
                    success: true
                });

            } catch (error) {

                console.error(
                    "DarkLens clear highlight error:",
                    error
                );

                sendResponse({
                    success: false,
                    error: error.message
                });
            }

            return true;
        }

        return false;
    }
);


// ============================================================
// INITIALIZATION
// ============================================================

try {

    injectDarkLensStyles();

    console.log(
        "DarkLens content script loaded successfully."
    );

} catch (error) {

    console.error(
        "DarkLens initialization error:",
        error
    );
}
// Evidence focus animation is separate from the persistent analysis highlights.
(function installDarkLensFocusStyle() {
    if (document.getElementById("darklens-focus-style")) return;
    const style = document.createElement("style");
    style.id = "darklens-focus-style";
    style.textContent = `
        .darklens-evidence-focus {
            outline: 4px solid #2563eb !important;
            outline-offset: 4px !important;
            background-color: #fde68a !important;
            box-shadow: 0 0 0 9px rgba(37,99,235,.28) !important;
            scroll-margin-top: 90px !important;
        }
    `;
    (document.head || document.documentElement).appendChild(style);
})();
