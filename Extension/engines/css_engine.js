// CSS / visual engine: Interface Interference (report 5.3).
// prominence = area * contrast * opacity; flag when ratio >= 4.0.
(function (root) {
    "use strict";
    const DL = (root.DarkLens = root.DarkLens || {});
    const THRESHOLD = 4.0;

    const DECLINE_RE = /\b(no,? thanks?|no thank you|decline|cancel|reject|deny|skip|not now|maybe later|no,? i\b|i (don'?t|do not)|dismiss|continue without|stay (free|basic)|remind me later|close)\b/i;
    const ACCEPT_RE = /\b(accept|agree|yes|buy|subscribe|continue|allow|sign ?up|add|get|start|upgrade|join|ok|confirm|claim|activate|try)\b/i;

    function classifyChoice(text) {
        const t = DL.clean(text);
        if (!t || t.length > 120) return null;
        if (DECLINE_RE.test(t)) return "decline";
        if (ACCEPT_RE.test(t)) return "accept";
        return null;
    }
    function metrics(el) {
        const cs = root.getComputedStyle(el);
        const r = el.getBoundingClientRect();
        return { area: Math.max(0, r.width) * Math.max(0, r.height),
                 contrast: DL.textContrast(el), opacity: DL.effectiveOpacity(el),
                 fontSize: parseFloat(cs.fontSize) || 0 };
    }
    function candidateControls(scope) {
        return Array.from(scope.querySelectorAll(
            "button,a,[role='button'],input[type='button'],input[type='submit']"))
            .filter(el => DL.isVisible(el) && !DL.isOurs(el));
    }

    // Pure decision function (unit-testable): returns finding or null.
    function comparePair(accept, decline) {
        const ratio = DL.prominenceRatio(accept, decline);
        const reasons = [];
        const areaRatio = decline.area > 0 ? accept.area / decline.area : Infinity;
        if (areaRatio >= 2) reasons.push(`accept option is ${areaRatio === Infinity ? "much" : areaRatio.toFixed(1) + "x"} larger`);
        if (accept.contrast / Math.max(decline.contrast, 0.01) >= 2)
            reasons.push(`contrast ${accept.contrast.toFixed(1)}:1 vs ${decline.contrast.toFixed(1)}:1`);
        if (decline.opacity < 0.6) reasons.push(`decline opacity ${decline.opacity.toFixed(2)}`);
        if (accept.fontSize > 0 && decline.fontSize > 0 && accept.fontSize / decline.fontSize >= 1.4)
            reasons.push(`font ${accept.fontSize}px vs ${decline.fontSize}px`);
        if (ratio < THRESHOLD) return null;
        const conf = Math.min(0.95, 0.6 + 0.1 * Math.log2(Math.min(ratio, 64) / THRESHOLD));
        return { ratio, confidence: +conf.toFixed(3), reasons };
    }

    function analyze(docRoot) {
        const findings = [];
        const scope = docRoot || document;
        const groups = new Map();                 // parent -> controls
        candidateControls(scope).forEach(el => {
            const p = el.closest("form,[role='dialog'],[class*='modal'],[class*='popup'],[class*='banner'],[class*='cookie']") || el.parentElement;
            if (!p) return;
            if (!groups.has(p)) groups.set(p, []);
            groups.get(p).push(el);
        });
        groups.forEach(list => {
            const accepts = [], declines = [];
            list.forEach(el => {
                const label = DL.clean(el.innerText || el.value || el.getAttribute("aria-label"));
                const kind = classifyChoice(label);
                if (kind === "accept") accepts.push({ el, label });
                if (kind === "decline") declines.push({ el, label });
            });
            if (!accepts.length || !declines.length) return;
            // strongest accept vs weakest decline in the same group
            accepts.forEach(a => a.m = metrics(a.el));
            declines.forEach(d => d.m = metrics(d.el));
            const A = accepts.reduce((x, y) => DL.prominence(x.m.area, x.m.contrast, x.m.opacity) >=
                                                DL.prominence(y.m.area, y.m.contrast, y.m.opacity) ? x : y);
            declines.forEach(D => {
                const res = comparePair(A.m, D.m);
                if (!res) return;
                findings.push({
                    module: "CSS", pattern: "interface_interference",
                    confidence: res.confidence, element_id: DL.elementId(D.el),
                    evidence: [`"${A.label}" vs "${D.label}": prominence ratio ${res.ratio === Infinity ? "inf" : res.ratio.toFixed(1)}`]
                              .concat(res.reasons),
                    details: { prominence_ratio: res.ratio === Infinity ? 9999 : +res.ratio.toFixed(2),
                               threshold: THRESHOLD, accept: A.m, decline: D.m }
                });
            });
        });
        return findings;
    }

    Object.assign(DL, { cssEngine: { analyze, comparePair, classifyChoice, THRESHOLD } });
    if (typeof module !== "undefined" && module.exports) module.exports = DL.cssEngine;
})(typeof globalThis !== "undefined" ? globalThis : this);
