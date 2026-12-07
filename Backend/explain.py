"""Explainability: turns each finding into a plain-language reason +
recommendation (every finding carries module, evidence, confidence, element)."""
from __future__ import annotations

REASONS = {
    "scarcity": "The text signals limited availability, which can pressure a quick decision.",
    "urgency": "The page applies time pressure (deadline or countdown) to rush the decision.",
    "confirmshaming": "The option to decline is worded to make you feel guilty or foolish.",
    "preselection": "An option, often a paid add-on or marketing consent, is already ticked for you.",
    "interface_interference": "One choice is made much more prominent than the alternative.",
    "nagging": "The page keeps interrupting you with the same prompt.",
    "forced_action": "An extra step is required before you can continue with what you wanted.",
}
RECOMMENDATIONS = {
    "scarcity": "Check stock or availability on another site before deciding.",
    "urgency": "Take your time; compare prices before buying. Genuine deals rarely vanish in minutes.",
    "confirmshaming": "Ignore the wording and choose the option that suits you.",
    "preselection": "Untick options you did not choose and review the total before paying.",
    "interface_interference": "Read both options carefully; the faint one may be the one you want.",
    "nagging": "You can dismiss the prompt; repeated prompts do not make the offer better.",
    "forced_action": "Check whether the extra step is really necessary before agreeing.",
}
MODULE_PHRASE = {
    "NLP": "language analysis", "DOM": "page-structure check",
    "CSS": "visual-layout check", "Behavior": "behaviour monitoring",
}


def explain(finding: dict) -> dict:
    pat = finding["pattern"]
    mods = [finding["module"]] + list(finding.get("supported_by", []))
    why = REASONS.get(pat, "This element may be manipulative.")
    how = " + ".join(MODULE_PHRASE.get(m, m) for m in mods)
    status = ("Possible" if finding["status"] == "possible" else "Detected")
    finding["explanation"] = f"{status} via {how}. {why}"
    finding["recommendation"] = RECOMMENDATIONS.get(pat, "Review this element carefully.")
    return finding
