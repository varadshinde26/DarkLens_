// DarkLens shared helpers (pure functions are unit-tested in Node).
(function (root) {
    "use strict";
    const DL = (root.DarkLens = root.DarkLens || {});

    // ---------- colour maths (WCAG 2.1) ----------
    function parseColor(str) {
        if (!str) return null;
        const m = String(str).match(/rgba?\(\s*([\d.]+)[,\s]+([\d.]+)[,\s]+([\d.]+)(?:[,\s/]+([\d.]+%?))?\s*\)/i);
        if (!m) return null;
        let a = 1;
        if (m[4] !== undefined) a = m[4].endsWith("%") ? parseFloat(m[4]) / 100 : parseFloat(m[4]);
        return { r: +m[1], g: +m[2], b: +m[3], a: isNaN(a) ? 1 : a };
    }
    function channel(c) {
        const s = c / 255;
        return s <= 0.03928 ? s / 12.92 : Math.pow((s + 0.055) / 1.055, 2.4);
    }
    function luminance(c) {
        return 0.2126 * channel(c.r) + 0.7152 * channel(c.g) + 0.0722 * channel(c.b);
    }
    function contrastRatio(c1, c2) {
        const l1 = luminance(c1), l2 = luminance(c2);
        const hi = Math.max(l1, l2), lo = Math.min(l1, l2);
        return (hi + 0.05) / (lo + 0.05);
    }
    function blend(fg, bg) {            // composite fg (with alpha) over opaque bg
        const a = fg.a === undefined ? 1 : fg.a;
        return { r: fg.r * a + bg.r * (1 - a), g: fg.g * a + bg.g * (1 - a),
                 b: fg.b * a + bg.b * (1 - a), a: 1 };
    }

    // ---------- prominence (report 5.3) ----------
    function prominence(area, contrast, opacity) {
        return area * contrast * opacity;
    }
    function prominenceRatio(a, b) {     // a = more prominent candidate
        const pa = prominence(a.area, a.contrast, a.opacity);
        const pb = prominence(b.area, b.contrast, b.opacity);
        if (pb <= 0) return pa > 0 ? Infinity : 1;
        return pa / pb;
    }

    // ---------- timers ----------
    const TIMER_RE = /(?:\b(\d{1,2}):(\d{2}):(\d{2})\b|\b(\d{1,2}):(\d{2})\b)/;
    function parseTimerSeconds(text) {
        const m = String(text || "").match(TIMER_RE);
        if (!m) return null;
        if (m[1] !== undefined) return (+m[1]) * 3600 + (+m[2]) * 60 + (+m[3]);
        const mm = +m[4], ss = +m[5];
        if (ss > 59) return null;
        return mm * 60 + ss;
    }

    // ---------- text ----------
    function clean(s) { return String(s || "").replace(/\s+/g, " ").trim(); }

    // ---------- DOM helpers (browser only) ----------
    let counter = 0;
    function elementId(el) {
        if (!el) return null;
        if (!el.dataset) return null;
        if (!el.dataset.dlId) el.dataset.dlId = "dl" + (++counter);
        return el.dataset.dlId;
    }
    function isOurs(node) {
        const el = node && node.nodeType === 1 ? node : node && node.parentElement;
        return !!(el && el.closest && el.closest(
            ".darklens-highlight,[data-darklens-flag],#darklens-tooltip,#darklens-styles,[id^='darklens-']"));
    }
    function isVisible(el) {
        if (!el || !el.getBoundingClientRect) return false;
        const cs = root.getComputedStyle(el);
        if (cs.display === "none" || cs.visibility === "hidden" || cs.visibility === "collapse") return false;
        const r = el.getBoundingClientRect();
        return r.width > 0 && r.height > 0;
    }
    function effectiveOpacity(el) {
        let o = 1;
        for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
            const v = parseFloat(root.getComputedStyle(n).opacity);
            if (!isNaN(v)) o *= v;
        }
        return o;
    }
    function effectiveBackground(el) {
        let layers = [];
        for (let n = el; n && n.nodeType === 1; n = n.parentElement) {
            const c = parseColor(root.getComputedStyle(n).backgroundColor);
            if (c && c.a > 0) { layers.push(c); if (c.a >= 1) break; }
        }
        let base = { r: 255, g: 255, b: 255, a: 1 };
        for (let i = layers.length - 1; i >= 0; i--) base = blend(layers[i], base);
        return base;
    }
    function textContrast(el) {
        const fg = parseColor(root.getComputedStyle(el).color) || { r: 0, g: 0, b: 0, a: 1 };
        const bg = effectiveBackground(el);
        return contrastRatio(blend(fg, bg), bg);
    }

    Object.assign(DL, { parseColor, luminance, contrastRatio, blend, prominence,
        prominenceRatio, parseTimerSeconds, TIMER_RE, clean, elementId, isOurs,
        isVisible, effectiveOpacity, effectiveBackground, textContrast });
    if (typeof module !== "undefined" && module.exports) module.exports = DL;
})(typeof globalThis !== "undefined" ? globalThis : this);
