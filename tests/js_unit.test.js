// Node unit tests for the pure functions of the browser engines.
// Run: node tests/js_unit.test.js
const assert = require("assert");
const path = require("path");
const E = p => path.join(__dirname, "..", "Extension", "engines", p);
const DL = require(E("util.js"));
const css = require(E("css_engine.js"));
const dom = require(E("dom_engine.js"));
const beh = require(E("behavior_engine.js"));
let pass = 0, fail = 0;
const t = (name, fn) => { try { fn(); pass++; console.log("PASS", name); } catch (e) { fail++; console.log("FAIL", name, "-", e.message); } };
const near = (a, b, eps = 0.01) => assert(Math.abs(a - b) <= eps, `${a} !~ ${b}`);

t("WCAG contrast black/white = 21", () => near(DL.contrastRatio({r:0,g:0,b:0},{r:255,g:255,b:255}), 21));
t("WCAG contrast identical = 1", () => near(DL.contrastRatio({r:9,g:9,b:9},{r:9,g:9,b:9}), 1));
t("parseColor rgb/rgba/percent alpha", () => {
  assert.deepStrictEqual(DL.parseColor("rgb(1, 2, 3)"), {r:1,g:2,b:3,a:1});
  assert.strictEqual(DL.parseColor("rgba(0,0,0,0.5)").a, 0.5);
  assert.strictEqual(DL.parseColor("rgb(0 0 0 / 50%)").a, 0.5);
});
t("parseColor invalid -> null", () => { assert.strictEqual(DL.parseColor("red"), null); assert.strictEqual(DL.parseColor(null), null); assert.strictEqual(DL.parseColor(""), null); });
t("blend alpha over white", () => near(DL.blend({r:0,g:0,b:0,a:0.5},{r:255,g:255,b:255,a:1}).r, 127.5));
t("timer hh:mm:ss", () => assert.strictEqual(DL.parseTimerSeconds("Deal ends in 00:09:57"), 597));
t("timer mm:ss", () => assert.strictEqual(DL.parseTimerSeconds("ends 09:57"), 597));
t("timer rejects seconds>59 / text / null", () => {
  assert.strictEqual(DL.parseTimerSeconds("v1:99"), null);
  assert.strictEqual(DL.parseTimerSeconds("no timer"), null);
  assert.strictEqual(DL.parseTimerSeconds(null), null);
});
t("prominence ratio zero denominator", () => assert.strictEqual(DL.prominenceRatio({area:1,contrast:1,opacity:1},{area:0,contrast:1,opacity:1}), Infinity));
t("CSS: ordinary primary/secondary NOT flagged (ratio<4)", () => {
  const a = {area: 120*40, contrast: 8, opacity: 1, fontSize: 16}, d = {area: 100*40, contrast: 7, opacity: 1, fontSize: 16};
  assert.strictEqual(css.comparePair(a, d), null);
});
t("CSS: big vs tiny faint flagged", () => {
  const a = {area: 300*70, contrast: 8, opacity: 1, fontSize: 22}, d = {area: 50*12, contrast: 1.6, opacity: 0.6, fontSize: 10};
  const r = css.comparePair(a, d); assert(r && r.ratio >= 4 && r.confidence <= 0.95 && r.confidence >= 0.6);
});
t("CSS: boundary ratio exactly 4.0 flagged, 3.99 not", () => {
  const d = {area: 100, contrast: 2, opacity: 1, fontSize: 14};
  assert(css.comparePair({area: 400, contrast: 2, opacity: 1, fontSize: 14}, d));
  assert.strictEqual(css.comparePair({area: 399, contrast: 2, opacity: 1, fontSize: 14}, d), null);
});
t("CSS: classify choice labels", () => {
  assert.strictEqual(css.classifyChoice("No thanks, I don't want to save"), "decline");
  assert.strictEqual(css.classifyChoice("Accept all"), "accept");
  assert.strictEqual(css.classifyChoice("Read the long article about shoes"), null);
  assert.strictEqual(css.classifyChoice(""), null);
});
t("DOM: preselection scoring", () => {
  assert(dom.scorePreselection("Add 1-year protection plan (Rs. 299)") >= 0.85);
  assert(dom.scorePreselection("Subscribe to newsletter") >= 0.7);
  assert.strictEqual(dom.scorePreselection("Remember me"), 0);
  assert(dom.scorePreselection("Gift wrap") > 0);   // pre-ticked optional extra is flagged by design
  assert.strictEqual(dom.scorePreselection("I have read the privacy notice"), 0);
  assert.strictEqual(dom.scorePreselection(""), 0);
});
t("DOM: gating regex positives/negatives", () => {
  assert(dom.GATE_RE.test("You must create an account to continue to checkout."));
  assert(dom.GATE_RE.test("Sign up to continue"));
  assert(!dom.GATE_RE.test("Sign in to see your order history."));
  assert(!dom.GATE_RE.test("Create account"));
});
t("Behaviour: timer reset detected", () => assert.deepStrictEqual(beh.analyzeTimerSeries([[0,5],[1,4],[2,3],[3,10]]), {resets:1, decreasing:2}));
t("Behaviour: normal countdown has no reset", () => assert.strictEqual(beh.analyzeTimerSeries([[0,9],[1,8],[2,7]]).resets, 0));
t("Behaviour: tiny increase (<=5s) ignored; empty/one sample ok", () => {
  assert.strictEqual(beh.analyzeTimerSeries([[0,5],[1,8]]).resets, 0);
  assert.deepStrictEqual(beh.analyzeTimerSeries([]), {resets:0, decreasing:0});
  assert.deepStrictEqual(beh.analyzeTimerSeries([[0,1]]), {resets:0, decreasing:0});
});
console.log(`\n${pass} passed, ${fail} failed`);
process.exit(fail ? 1 : 0);
