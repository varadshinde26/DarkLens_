import re
from typing import Dict, Any


# ============================================================
# DARKLENS FEATURE EXTRACTOR
# ============================================================

URGENCY_WORDS = [
    "hurry",
    "act now",
    "limited time",
    "ends today",
    "ending soon",
    "expires",
    "offer ends",
    "last chance",
    "don't miss",
    "only today",
    "time is running out",
    "flash sale"
]

SCARCITY_WORDS = [
    "only",
    "left",
    "remaining",
    "limited stock",
    "few left",
    "low stock",
    "selling fast",
    "almost gone",
    "last few",
    "limited availability"
]

CONFIRMSHAMING_WORDS = [
    "no thanks",
    "i don't want",
    "i don't need",
    "no thank you",
    "i'd rather miss",
    "decline"
]

PROMOTIONAL_WORDS = [
    "sale",
    "discount",
    "offer",
    "deal",
    "premium",
    "special offer",
    "save",
    "coupon",
    "exclusive"
]

ADDON_WORDS = [
    "protection",
    "insurance",
    "premium",
    "add-on",
    "extended warranty",
    "warranty",
    "subscription"
]


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize_text(text: str) -> str:

    if not text:
        return ""

    text = text.lower()

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ============================================================
# COUNT KEYWORDS
# ============================================================

def count_keywords(
    text: str,
    keywords: list
) -> int:

    count = 0

    for keyword in keywords:

        if keyword.lower() in text:

            count += 1

    return count


# ============================================================
# COUNTDOWN DETECTION
# ============================================================

def detect_countdown(text: str) -> int:

    patterns = [

        r"\b\d{1,2}:\d{2}\b",

        r"\b\d{1,2}:\d{2}:\d{2}\b",

        r"\b\d+\s+(seconds?|minutes?|hours?)\s+(left|remaining)\b"

    ]

    for pattern in patterns:

        if re.search(
            pattern,
            text,
            re.IGNORECASE
        ):

            return 1

    return 0


# ============================================================
# EXTRACT FEATURES
# ============================================================

def extract_features(
    page: Dict[str, Any]
) -> Dict[str, Any]:

    text = normalize_text(
        page.get("text", "")
    )

    # --------------------------------------------------------
    # DOM FEATURES
    # --------------------------------------------------------

    buttons = int(
        page.get("buttons", 0)
    )

    links = int(
        page.get("links", 0)
    )

    forms = int(
        page.get("forms", 0)
    )

    inputs = int(
        page.get("inputs", 0)
    )

    checkboxes = int(
        page.get("checkboxes", 0)
    )

    # --------------------------------------------------------
    # TEXT FEATURES
    # --------------------------------------------------------

    urgency_count = count_keywords(
        text,
        URGENCY_WORDS
    )

    scarcity_count = count_keywords(
        text,
        SCARCITY_WORDS
    )

    confirmshaming_count = count_keywords(
        text,
        CONFIRMSHAMING_WORDS
    )

    promotional_count = count_keywords(
        text,
        PROMOTIONAL_WORDS
    )

    addon_count = count_keywords(
        text,
        ADDON_WORDS
    )

    # --------------------------------------------------------
    # SPECIAL FEATURES
    # --------------------------------------------------------

    countdown_present = detect_countdown(
        text
    )

    # --------------------------------------------------------
    # COMBINATION FEATURES
    # --------------------------------------------------------

    checkbox_addon_signal = int(
        checkboxes > 0
        and addon_count > 0
    )

    form_required_signal = int(
        forms > 0
        and (
            "required" in text
            or "mandatory" in text
            or "must" in text
        )
    )

    # --------------------------------------------------------
    # TEXT STATISTICS
    # --------------------------------------------------------

    word_count = len(
        text.split()
    )

    character_count = len(
        text
    )

    # --------------------------------------------------------
    # FINAL FEATURE VECTOR
    # --------------------------------------------------------

    features = {

        # Text features

        "urgency_keyword_count":
            urgency_count,

        "scarcity_keyword_count":
            scarcity_count,

        "confirmshaming_keyword_count":
            confirmshaming_count,

        "promotional_keyword_count":
            promotional_count,

        "addon_keyword_count":
            addon_count,

        # Special features

        "countdown_present":
            countdown_present,

        # DOM features

        "button_count":
            buttons,

        "link_count":
            links,

        "form_count":
            forms,

        "input_count":
            inputs,

        "checkbox_count":
            checkboxes,

        # Combination features

        "checkbox_addon_signal":
            checkbox_addon_signal,

        "form_required_signal":
            form_required_signal,

        # Text statistics

        "word_count":
            word_count,

        "character_count":
            character_count

    }

    return features