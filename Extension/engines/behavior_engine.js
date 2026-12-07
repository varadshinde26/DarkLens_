// Behaviour engine: MutationObserver-based detection of countdown resets and
// repeated / delayed popups (report 5.3).  Observes continuously after start().
(function (root) {
    "use strict";
    const DL = (root.DarkLens = root.DarkLens || {});

    // ---- pure helpers (unit-tested) ----
    // series: [[t_ms, seconds], ...]  -> {resets, decreasing}
    function analyzeTimerSeries(series, minJump) {
        minJump = minJump === undefined ? 5 : minJump;
        let resets = 0, decreasing = 0;
        for (let i = 1; i < series.length; i++) {
            const d = series[i][1] - series[i - 1][1];
            if (d < 0) decreasing++;
            else if (d > minJump) resets++;
        }
        return { resets, decreasing };
    }

    const state = {
        started: false, startedAt: 0, observer: null, firstInteraction: null,
        timers: new Map(),      // element id -> {series, text}
        popups: new Map(),      // signature -> {count, times, visible, el}
        mutationCount: 0, pending: null,
    };
    const MAX_SAMPLES = 400;

    function now() { return (root.performance && performance.now()) || Date.now(); }

    function recordTimer(el) {
        const text = DL.clean(el.innerText || el.textContent);
        if (text.length > 80) return;
        const secs = DL.parseTimerSeconds(text);
        if (secs === null) return;
        const id = DL.elementId(el);
        if (!id) return;
        let rec = state.timers.get(id);
        if (!rec) { rec = { series: [], text }; state.timers.set(id, rec); }
        const last = rec.series[rec.series.length - 1];
        if (!last || last[1] !== secs) {
            rec.series.push([now(), secs]);
            if (rec.series.length > MAX_SAMPLES) rec.series.shift();
        }
        rec.text = text;
    }

    function looksLikeOverlay(el) {
        if (!el || el.nodeType !== 1 || DL.isOurs(el)) return false;
        const role = el.getAttribute("role");
        if (role === "dialog" || role === "alertdialog" || el.getAttribute("aria-modal") === "true") return true;
        const cs = root.getComputedStyle(el);
        if (cs.position !== "fixed" && cs.position !== "absolute") return false;
        const z = parseInt(cs.zIndex, 10);
        if (isNaN(z) || z < 50) return false;
        const r = el.getBoundingClientRect();
        return r.width * r.height >= root.innerWidth * root.innerHeight * 0.08;
    }
    function signature(el) {
        return DL.clean(el.innerText).toLowerCase().replace(/\d+/g, "#").slice(0, 60) || el.tagName;
    }
    function trackOverlay(el) {
        if (!looksLikeOverlay(el)) return;
        if (!DL.isVisible(el)) return;
        const sig = signature(el);
        let rec = state.popups.get(sig);
        if (!rec) { rec = { count: 0, times: [], visible: false, el, autoDelayMs: null }; state.popups.set(sig, rec); }
        rec.el = el;
        if (!rec.visible) {
            rec.visible = true; rec.count++; rec.times.push(now());
            if (rec.count === 1 && state.firstInteraction === null)
                rec.autoDelayMs = now() - state.startedAt;   // appeared with no user action
        }
    }
    function refreshPopupVisibility() {
        state.popups.forEach(rec => {
            if (rec.visible && (!rec.el.isConnected || !DL.isVisible(rec.el))) rec.visible = false;
        });
    }

    function process(records) {
        for (const m of records) {
            if (DL.isOurs(m.target)) continue;
            state.mutationCount++;
            if (m.type === "characterData" || m.type === "childList") {
                let el = m.target.nodeType === 1 ? m.target : m.target.parentElement;
                for (let hops = 0; el && hops < 3; hops++, el = el.parentElement) {
                    const t = DL.clean(el.innerText || el.textContent);
                    if (t.length <= 80 && DL.parseTimerSeconds(t) !== null) { recordTimer(el); break; }
                }
            }
            if (m.type === "childList") {
                m.addedNodes.forEach(n => {
                    if (n.nodeType !== 1 || DL.isOurs(n)) return;
                    trackOverlay(n);
                    n.querySelectorAll && n.querySelectorAll("[role='dialog'],[aria-modal='true'],[class*='modal'],[class*='popup'],[class*='overlay']")
                        .forEach(trackOverlay);
                });
            }
            if (m.type === "attributes" && m.target.nodeType === 1) trackOverlay(m.target);
        }
        refreshPopupVisibility();
    }

    function start() {
        if (state.started || !root.MutationObserver || !document.body) return false;
        state.started = true; state.startedAt = now();
        ["click", "keydown", "touchstart"].forEach(ev =>
            document.addEventListener(ev, e => { if (e.isTrusted && state.firstInteraction === null) state.firstInteraction = now(); },
                                      { capture: true, passive: true }));
        let timer = null, buf = [];
        state.observer = new MutationObserver(recs => {   // debounced batch (50 ms)
            buf.push.apply(buf, recs);
            if (timer) return;
            timer = setTimeout(() => { const b = buf; buf = []; timer = null; try { process(b); } catch (e) { console.warn("DarkLens behaviour:", e); } }, 50);
        });
        state.observer.observe(document.body, { childList: true, subtree: true, characterData: true,
                                                attributes: true, attributeFilter: ["style", "class", "hidden", "aria-hidden"] });
        // seed with what already exists
        document.querySelectorAll("span,div,p,strong,b,time,small,li,td").forEach(el => {
            if (el.children.length <= 3 && !DL.isOurs(el)) recordTimer(el);
        });
        document.querySelectorAll("[role='dialog'],[aria-modal='true'],[class*='modal'],[class*='popup']").forEach(trackOverlay);
        return true;
    }
    function stop() { if (state.observer) state.observer.disconnect(); state.started = false; }

    function analyze() {
        const out = [];
        state.timers.forEach((rec, id) => {
            const r = analyzeTimerSeries(rec.series);
            if (r.resets > 0) {
                out.push({ module: "Behavior", pattern: "urgency", confidence: r.resets >= 2 ? 0.95 : 0.9, element_id: id,
                           evidence: [`Countdown "${rec.text}" restarted ${r.resets} time(s) without user action`],
                           details: { resets: r.resets, samples: rec.series.length } });
            } else if (r.decreasing >= 3) {
                out.push({ module: "Behavior", pattern: "urgency", confidence: 0.5, element_id: id,
                           evidence: [`Live countdown observed ticking down ("${rec.text}")`],
                           details: { decreasing_steps: r.decreasing } });
            }
        });
        state.popups.forEach(rec => {
            const eid = rec.el && rec.el.isConnected ? DL.elementId(rec.el) : null;
            if (rec.count >= 2) {
                out.push({ module: "Behavior", pattern: "nagging", confidence: rec.count >= 3 ? 0.85 : 0.68, element_id: eid,
                           evidence: [`Same popup appeared ${rec.count} times`],
                           details: { appearances: rec.count } });
            } else if (rec.autoDelayMs !== null && rec.autoDelayMs > 1500) {
                out.push({ module: "Behavior", pattern: "nagging", confidence: 0.40, element_id: eid,
                           evidence: [`Popup appeared automatically ${(rec.autoDelayMs / 1000).toFixed(1)}s after load`],
                           details: { delay_ms: Math.round(rec.autoDelayMs) } });
            }
        });
        return out;
    }
    function stats() {
        return { started: state.started, mutations: state.mutationCount,
                 timers: state.timers.size, popups: state.popups.size,
                 observed_ms: state.started ? Math.round(now() - state.startedAt) : 0 };
    }

    Object.assign(DL, { behaviorEngine: { start, stop, analyze, stats, analyzeTimerSeries, _state: state } });
    if (typeof module !== "undefined" && module.exports) module.exports = DL.behaviorEngine;
})(typeof globalThis !== "undefined" ? globalThis : this);
