// DOM engine: Preselection, Forced Action, countdown element (report 5.3).
(function (root) {
    "use strict";
    const DL = (root.DarkLens = root.DarkLens || {});

    const ADDON_RE = /(insurance|protection|warranty|add-?on|premium|subscri|newsletter|marketing|promotion|offers?\b|donat|gift|trial|auto-?renew|membership|share (my|your) (data|information)|partners?\b|priority|express|upgrade)/i;
    const STRONG_RE = /(insurance|protection|warranty|donat|[₹$€£]\s?\d|\brs\.?\s?\d|auto-?renew)/i;
    const BENIGN_RE = /(remember me|keep me (signed|logged)|stay (signed|logged))/i;
    const GATE_RE = /((create an account|sign ?up|log ?in|sign ?in|register)\s+(is\s+)?(required\s+)?to\s+(continue|proceed|checkout|check out|complete (your )?(order|purchase))|account (is )?required to (continue|checkout|proceed)|you must (create|register|sign|log)[^.]{0,40}(to|before)\s+(continue|proceed|checkout|check out|complete)|must (create|register|sign ?up|log ?in)[^.]{0,40}(to|before)\s+(continue|proceed|checkout|check out))/i;
    const CLOSE_RE = /(close|dismiss|no,? thanks?|cancel|skip|not now|maybe later|×|✕|✖|\bx\b)/i;
    const COUNTDOWN_CTX = /(left|ends?|ending|remaining|expires?|hurry|sale|offer|deal|hours?|mins?|minutes?|seconds?|timer|countdown|only)/i;

    function labelText(el) {
        let t = "";
        if (el.id) {
            const l = document.querySelector(`label[for="${CSS.escape(el.id)}"]`);
            if (l) t += " " + l.innerText;
        }
        const wrap = el.closest("label");
        if (wrap) t += " " + wrap.innerText;
        t += " " + (el.getAttribute("aria-label") || "") + " " + (el.getAttribute("name") || "");
        if (DL.clean(t).length < 3) {
            const sib = el.nextSibling && el.nextSibling.textContent;
            if (sib) t += " " + sib;
            if (el.parentElement) t += " " + el.parentElement.innerText;
        }
        return DL.clean(t).slice(0, 200);
    }

    // Pure: decide preselection confidence from label text (unit-tested).
    function scorePreselection(label) {
        if (!label || BENIGN_RE.test(label) || !ADDON_RE.test(label)) return 0;
        if (STRONG_RE.test(label)) return 0.88;
        return 0.72;
    }

    function preselection() {
        const out = [];
        document.querySelectorAll("input[type='checkbox'],input[type='radio']").forEach(el => {
            if (!el.checked || el.dataset.dlTouched || el.disabled || DL.isOurs(el)) return;
            if (!DL.isVisible(el) && !(el.closest("label") && DL.isVisible(el.closest("label")))) return;
            const label = labelText(el);
            const conf = scorePreselection(label);
            if (!conf) return;
            out.push({ module: "DOM", pattern: "preselection", confidence: conf,
                       element_id: DL.elementId(el.closest("label") || el),
                       evidence: [label.slice(0, 120), "checked on page load, never changed by user"],
                       details: { type: el.type, name: el.name || null } });
        });
        return out;
    }

    function forcedAction() {
        const out = [];
        const seen = new Set();
        // (a) explicit gating wording on visible elements
        document.querySelectorAll("p,span,div,h1,h2,h3,h4,label,li,button,a,small").forEach(el => {
            if (DL.isOurs(el) || el.children.length > 3) return;
            const t = DL.clean(el.innerText);
            if (t.length < 8 || t.length > 160 || !GATE_RE.test(t) || !DL.isVisible(el)) return;
            const id = DL.elementId(el);
            if (seen.has(id)) return;
            seen.add(id);
            out.push({ module: "DOM", pattern: "forced_action", confidence: 0.72, element_id: id,
                       evidence: [t], details: { rule: "gating-text" } });
        });
        // (b) full-screen blocking overlay with no way to dismiss it
        const vw = root.innerWidth, vh = root.innerHeight;
        document.querySelectorAll("body *").forEach(el => {
            if (DL.isOurs(el)) return;
            const cs = root.getComputedStyle(el);
            if (cs.position !== "fixed" || !DL.isVisible(el)) return;
            const r = el.getBoundingClientRect();
            if (r.width < vw * 0.6 || r.height < vh * 0.6) return;
            if (parseFloat(cs.opacity) < 0.1 || cs.pointerEvents === "none") return;
            const controls = el.querySelectorAll("button,a,input[type='button'],input[type='submit'],[role='button']");
            if (!controls.length) return;                      // purely decorative backdrop
            const dismiss = Array.from(el.querySelectorAll("button,a,[role='button'],[aria-label]"))
                .some(c => CLOSE_RE.test(DL.clean(c.innerText || c.getAttribute("aria-label") || "")));
            if (dismiss) return;
            const id = DL.elementId(el);
            out.push({ module: "DOM", pattern: "forced_action", confidence: 0.65, element_id: id,
                       evidence: ["Full-screen overlay without a close or decline option"],
                       details: { rule: "blocking-overlay" } });
        });
        return out;
    }

    function countdownElements() {
        const out = [];
        const done = new Set();
        document.querySelectorAll("span,div,p,strong,b,h1,h2,h3,h4,h5,time,li,small,td").forEach(el => {
            if (DL.isOurs(el) || el.children.length > 4) return;
            const own = DL.clean(el.innerText);
            if (own.length < 4 || own.length > 80 || DL.parseTimerSeconds(own) === null) return;
            if (!DL.isVisible(el)) return;
            const ctx = own + " " + DL.clean(el.parentElement ? el.parentElement.innerText : "").slice(0, 120);
            if (!COUNTDOWN_CTX.test(ctx)) return;
            const id = DL.elementId(el);
            if (done.has(id)) return;
            done.add(id);
            out.push({ module: "DOM", pattern: "urgency", confidence: 0.55, element_id: id,
                       evidence: [own, "countdown-style timer element"],
                       details: { seconds: DL.parseTimerSeconds(own) } });
        });
        return out;
    }

    function analyze() {
        return [].concat(preselection(), forcedAction(), countdownElements());
    }

    Object.assign(DL, { domEngine: { analyze, scorePreselection, preselection, forcedAction, countdownElements, GATE_RE, ADDON_RE } });
    if (typeof module !== "undefined" && module.exports) module.exports = DL.domEngine;
})(typeof globalThis !== "undefined" ? globalThis : this);
