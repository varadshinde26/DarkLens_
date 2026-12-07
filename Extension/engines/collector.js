// Collector: builds the /analyze payload (segments + local engine findings).
(function (root) {
    "use strict";
    const DL = (root.DarkLens = root.DarkLens || {});
    const SKIP = new Set(["SCRIPT", "STYLE", "NOSCRIPT", "SVG", "CODE", "PRE", "TEXTAREA", "SELECT", "OPTION", "HEAD", "IFRAME", "CANVAS"]);
    const BLOCK = new Set(["DIV", "P", "SECTION", "ARTICLE", "UL", "OL", "LI", "TABLE", "TBODY", "TR", "TD", "TH", "FORM", "HEADER", "FOOTER", "NAV", "MAIN", "ASIDE", "H1", "H2", "H3", "H4", "H5", "H6", "BLOCKQUOTE", "FIELDSET"]);
    const MAX_SEGMENTS = 300, MAX_LEN = 200, MAX_ELEMENTS = 6000;

    function segments() {
        const out = [], seen = new Set();
        let visited = 0;
        function push(el, text) {
            text = DL.clean(text);
            if (text.length < 2 || text.length > MAX_LEN) return;
            const k = text.toLowerCase();
            if (seen.has(k)) return;
            seen.add(k);
            out.push({ text, element_id: DL.elementId(el) });
        }
        function walk(el) {
            if (out.length >= MAX_SEGMENTS || ++visited > MAX_ELEMENTS) return;
            if (SKIP.has(el.tagName.toUpperCase()) || DL.isOurs(el)) return;
            if (!DL.isVisible(el)) return;
            const kids = Array.from(el.children);
            const hasBlockKid = kids.some(k => BLOCK.has(k.tagName));
            if (!hasBlockKid) { push(el, el.innerText); return; }
            let own = "";
            el.childNodes.forEach(n => { if (n.nodeType === 3) own += " " + n.nodeValue; });
            push(el, own);
            kids.forEach(walk);
        }
        if (document.body) walk(document.body);
        return out;
    }

    function trackUserTouch() {
        ["change", "click"].forEach(ev => document.addEventListener(ev, e => {
            if (!e.isTrusted) return;
            const t = e.target;
            if (t && t.matches && t.matches("input[type='checkbox'],input[type='radio']")) t.dataset.dlTouched = "1";
            const lab = t && t.closest && t.closest("label");
            const inp = lab && lab.querySelector && lab.querySelector("input[type='checkbox'],input[type='radio']");
            if (inp) inp.dataset.dlTouched = "1";
        }, { capture: true, passive: true }));
    }

    function collect() {
        const t0 = performance.now();
        const timings = {};
        let local = [];
        const run = (name, fn) => {
            const s = performance.now();
            try { local = local.concat(fn()); } catch (e) { console.warn("DarkLens " + name + " failed:", e); }
            timings[name] = Math.round(performance.now() - s);
        };
        let segs = [];
        const s0 = performance.now();
        try { segs = segments(); } catch (e) { console.warn("DarkLens extraction failed:", e); }
        timings.extract = Math.round(performance.now() - s0);
        run("dom", () => DL.domEngine.analyze());
        run("css", () => DL.cssEngine.analyze());
        run("behavior", () => DL.behaviorEngine.analyze());
        const q = s => document.querySelectorAll(s).length;
        return {
            url: location.href, title: document.title || "",
            segments: segs, local_findings: local,
            buttons: q("button"), links: q("a"), forms: q("form"),
            inputs: q("input"), checkboxes: q("input[type='checkbox']"),
            text: "",   // full page text is deliberately NOT sent (privacy): only short segments leave the browser
            client_timings_ms: Object.assign(timings, { collect_total: Math.round(performance.now() - t0) }),
            behavior_stats: DL.behaviorEngine.stats(),
        };
    }

    function init() { trackUserTouch(); DL.behaviorEngine.start(); }
    Object.assign(DL, { collector: { collect, segments, init } });
    if (typeof module !== "undefined" && module.exports) module.exports = DL.collector;
})(typeof globalThis !== "undefined" ? globalThis : this);
