import re
from typing import List, Dict, Any


# ============================================================
# DARKLENS ANALYSIS ENGINE V4
# ============================================================
# Explainable rule-based dark-pattern detection
#
# V4 improvements:
# - Uses individual DOM text blocks when available
# - Produces precise evidence
# - Avoids concatenated webpage text
# - Keeps existing detection categories
# - Keeps existing confidence/risk calculation
# - Supports countdown detection
# - Supports DOM checkbox/form detection
# ============================================================


# ============================================================
# PATTERN DEFINITIONS
# ============================================================

PATTERNS = {

    "scarcity": {
        "keywords": [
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
        ],
        "weight": 15,
        "explanation":
            "The page uses limited-availability language that may create artificial scarcity pressure."
    },

    "urgency": {
        "keywords": [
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
        ],
        "weight": 15,
        "explanation":
            "The page uses time-pressure or urgency language that may push users toward a quick decision."
    },

    "confirmshaming": {
        "keywords": [
            "no thanks",
            "i don't want",
            "i don't need",
            "no, i don't want",
            "i'd rather miss",
            "no thank you",
            "decline"
        ],
        "weight": 18,
        "explanation":
            "The interface appears to use emotionally negative wording for rejecting an option."
    },

    "preselection": {
        "keywords": [
            "protection",
            "insurance",
            "premium",
            "add-on",
            "extended warranty",
            "subscription"
        ],
        "weight": 12,
        "explanation":
            "The page may encourage an additional purchase through a preselected or prominently presented option."
    },

    "forced_action": {
        "keywords": [
            "required",
            "must",
            "mandatory",
            "continue to checkout",
            "complete registration",
            "sign up to continue",
            "login to continue"
        ],
        "weight": 14,
        "explanation":
            "The interface may require an action before allowing the user to continue."
    },

    "interface_interference": {
        "keywords": [
            "recommended",
            "best choice",
            "most popular",
            "special offer",
            "premium",
            "featured"
        ],
        "weight": 10,
        "explanation":
            "The interface may visually or linguistically prioritize one choice over alternatives."
    },

    "nagging": {
        "keywords": [
            "remind me later",
            "subscribe",
            "enable notifications",
            "turn on notifications",
            "download our app",
            "install our app",
            "sign up"
        ],
        "weight": 8,
        "explanation":
            "The page contains repeated or persistent requests that may interrupt the user's intended task."
    }
}


# ============================================================
# TEXT NORMALIZATION
# ============================================================

def normalize_text(text: str) -> str:

    if not text:
        return ""

    text = str(text).lower()

    text = re.sub(
        r"\s+",
        " ",
        text
    )

    return text.strip()


# ============================================================
# NORMALIZE TEXT BLOCKS
# ============================================================

def get_text_blocks(
    page: Dict[str, Any]
) -> List[str]:

    blocks = page.get(
        "text_blocks",
        []
    )

    if not isinstance(
        blocks,
        list
    ):
        return []

    cleaned = []

    for block in blocks:

        if block is None:
            continue

        block = re.sub(
            r"\s+",
            " ",
            str(block)
        ).strip()

        if not block:
            continue

        # Ignore extremely large containers.
        if len(block) > 250:
            continue

        # Remove duplicates.
        if block.lower() not in [
            item.lower()
            for item in cleaned
        ]:
            cleaned.append(block)

    return cleaned


# ============================================================
# FIND MATCHES
# ============================================================

def find_matches(
    text: str,
    keywords: List[str]
) -> List[str]:

    matches = []

    if not text:
        return matches

    for keyword in keywords:

        if keyword.lower() in text:

            matches.append(
                keyword
            )

    return matches


# ============================================================
# FIND MATCHING DOM BLOCKS
# ============================================================

def find_block_evidence(
    text_blocks: List[str],
    keywords: List[str]
) -> List[str]:

    evidence = []

    if not text_blocks:
        return evidence

    # --------------------------------------------------------
    # Longer phrases first.
    # This prevents "premium" from being preferred over
    # "Add Premium Protection for ₹499".
    # --------------------------------------------------------

    sorted_keywords = sorted(
        keywords,
        key=len,
        reverse=True
    )

    for block in text_blocks:

        block_lower = block.lower()

        matched = False

        for keyword in sorted_keywords:

            if keyword.lower() in block_lower:

                matched = True
                break

        if not matched:
            continue

        # ----------------------------------------------------
        # Avoid generic parent/container blocks.
        # ----------------------------------------------------

        if len(block) > 160:
            continue

        # ----------------------------------------------------
        # Avoid duplicate evidence.
        # ----------------------------------------------------

        duplicate = any(
            existing.lower() ==
            block.lower()
            for existing in evidence
        )

        if not duplicate:

            evidence.append(
                block
            )

    return evidence


# ============================================================
# FIND PRECISE EVIDENCE FROM FLAT TEXT
# ============================================================
# Fallback only.
#
# Normally V4 should use text_blocks.
# ============================================================

def find_evidence_for_keyword(
    original_text: str,
    keyword: str
) -> str:

    if not original_text or not keyword:
        return ""

    cleaned_text = re.sub(
        r"\s+",
        " ",
        str(original_text)
    ).strip()

    position = cleaned_text.lower().find(
        keyword.lower()
    )

    if position == -1:
        return ""

    # --------------------------------------------------------
    # First try common punctuation boundaries.
    # --------------------------------------------------------

    start = position

    while start > 0:

        if cleaned_text[
            start - 1
        ] in ".!?;\n":

            break

        start -= 1

    end = position + len(keyword)

    while end < len(cleaned_text):

        if cleaned_text[
            end
        ] in ".!?;\n":

            end += 1
            break

        end += 1

    phrase = cleaned_text[
        start:end
    ].strip()

    # --------------------------------------------------------
    # Hard limit.
    # --------------------------------------------------------

    if len(phrase) > 120:

        center = (
            position -
            start
        )

        local_start = max(
            0,
            center - 45
        )

        local_end = min(
            len(phrase),
            center +
            len(keyword) +
            55
        )

        phrase = phrase[
            local_start:local_end
        ].strip()

    return phrase


# ============================================================
# FIND BEST EVIDENCE
# ============================================================

def find_best_evidence(
    original_text: str,
    text_blocks: List[str],
    matches: List[str]
) -> List[str]:

    evidence = []

    # --------------------------------------------------------
    # PRIMARY METHOD:
    # Use actual DOM text blocks.
    # --------------------------------------------------------

    if text_blocks:

        evidence = find_block_evidence(
            text_blocks,
            matches
        )

        if evidence:

            return evidence[:5]

    # --------------------------------------------------------
    # FALLBACK:
    # Use flat body text.
    # --------------------------------------------------------

    for keyword in matches:

        if keyword == "countdown timer":
            continue

        phrase = find_evidence_for_keyword(
            original_text,
            keyword
        )

        if (
            phrase
            and phrase not in evidence
        ):

            evidence.append(
                phrase
            )

    return evidence[:5]


# ============================================================
# COUNTDOWN DETECTION
# ============================================================

def detect_countdown(
    text: str
) -> bool:

    if not text:
        return False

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

            return True

    return False


# ============================================================
# COUNTDOWN EVIDENCE
# ============================================================

def find_countdown_evidence(
    original_text: str,
    text_blocks: List[str]
) -> List[str]:

    evidence = []

    countdown_patterns = [

        r"\b\d{1,2}:\d{2}\b",

        r"\b\d{1,2}:\d{2}:\d{2}\b",

        r"\b\d+\s+(?:seconds?|minutes?|hours?)\s+(?:left|remaining)\b"
    ]

    # --------------------------------------------------------
    # PRIMARY:
    # Search individual DOM blocks.
    # --------------------------------------------------------

    for block in text_blocks:

        for pattern in countdown_patterns:

            if re.search(
                pattern,
                block,
                re.IGNORECASE
            ):

                if block not in evidence:

                    evidence.append(
                        block
                    )

                break

    if evidence:

        return evidence[:5]

    # --------------------------------------------------------
    # FALLBACK:
    # Search flat text.
    # --------------------------------------------------------

    if not original_text:
        return evidence

    cleaned_text = re.sub(
        r"\s+",
        " ",
        str(original_text)
    ).strip()

    for pattern in countdown_patterns:

        match = re.search(
            pattern,
            cleaned_text,
            re.IGNORECASE
        )

        if not match:
            continue

        start = match.start()
        end = match.end()

        phrase_start = start

        while phrase_start > 0:

            if cleaned_text[
                phrase_start - 1
            ] in ".!?;\n":

                break

            phrase_start -= 1

        phrase_end = end

        while phrase_end < len(
            cleaned_text
        ):

            if cleaned_text[
                phrase_end
            ] in ".!?;\n":

                phrase_end += 1
                break

            phrase_end += 1

        phrase = cleaned_text[
            phrase_start:phrase_end
        ].strip()

        if len(phrase) > 120:

            phrase = match.group(
                0
            )

        if phrase not in evidence:

            evidence.append(
                phrase
            )

    return evidence[:5]


# ============================================================
# ADD-ON / PRESELECTION EVIDENCE
# ============================================================

def find_addon_evidence(
    original_text: str,
    text_blocks: List[str]
) -> List[str]:

    keywords = [
        "protection",
        "insurance",
        "premium",
        "warranty",
        "subscription",
        "add-on"
    ]

    # --------------------------------------------------------
    # PRIMARY:
    # Individual DOM blocks.
    # --------------------------------------------------------

    evidence = find_block_evidence(
        text_blocks,
        keywords
    )

    if evidence:

        return evidence[:5]

    # --------------------------------------------------------
    # FALLBACK.
    # --------------------------------------------------------

    for keyword in keywords:

        phrase = find_evidence_for_keyword(
            original_text,
            keyword
        )

        if (
            phrase
            and phrase not in evidence
        ):

            evidence.append(
                phrase
            )

    return evidence[:5]


# ============================================================
# MAIN ANALYSIS
# ============================================================

def analyze_page(
    page: Dict[str, Any]
) -> Dict[str, Any]:

    # ========================================================
    # ORIGINAL TEXT
    # ========================================================

    original_text = page.get(
        "text",
        ""
    )

    if original_text is None:
        original_text = ""

    original_text = str(
        original_text
    )

    # ========================================================
    # DOM TEXT BLOCKS
    # ========================================================

    text_blocks = get_text_blocks(
        page
    )

    # ========================================================
    # NORMALIZED TEXT
    # ========================================================

    text = normalize_text(
        original_text
    )

    # Use DOM blocks to construct a clean searchable text
    # when available.
    if text_blocks:

        block_text = normalize_text(
            " ".join(
                text_blocks
            )
        )

        if block_text:

            detection_text = block_text

        else:

            detection_text = text

    else:

        detection_text = text

    detections = []

    # ========================================================
    # TEXT-BASED DETECTION
    # ========================================================

    for pattern_name, config in PATTERNS.items():

        matches = find_matches(
            detection_text,
            config["keywords"]
        )

        if not matches:
            continue

        # ----------------------------------------------------
        # Confidence
        # ----------------------------------------------------

        confidence = 70

        if len(matches) >= 2:

            confidence += 10

        if len(matches) >= 3:

            confidence += 5

        confidence = min(
            confidence,
            95
        )

        # ----------------------------------------------------
        # Precise DOM evidence
        # ----------------------------------------------------

        evidence = find_best_evidence(
            original_text,
            text_blocks,
            matches
        )

        detections.append({

            "pattern":
                pattern_name,

            "confidence":
                confidence,

            "matches":
                matches,

            "evidence":
                evidence,

            "explanation":
                config["explanation"]
        })

    # ========================================================
    # COUNTDOWN / URGENCY
    # ========================================================

    if detect_countdown(
        detection_text
    ):

        urgency_detection = None

        for detection in detections:

            if (
                detection["pattern"]
                == "urgency"
            ):

                urgency_detection = (
                    detection
                )

                break

        countdown_evidence = (
            find_countdown_evidence(
                original_text,
                text_blocks
            )
        )

        if urgency_detection:

            if (
                "countdown timer"
                not in urgency_detection[
                    "matches"
                ]
            ):

                urgency_detection[
                    "matches"
                ].append(
                    "countdown timer"
                )

            urgency_detection[
                "confidence"
            ] = min(
                max(
                    urgency_detection[
                        "confidence"
                    ],
                    90
                ),
                95
            )

            urgency_detection[
                "explanation"
            ] = (
                "The page uses multiple time-pressure "
                "signals, including urgency wording "
                "and a countdown timer."
            )

            for item in countdown_evidence:

                if (
                    item not in
                    urgency_detection[
                        "evidence"
                    ]
                ):

                    urgency_detection[
                        "evidence"
                    ].append(
                        item
                    )

        else:

            detections.append({

                "pattern":
                    "urgency",

                "confidence":
                    90,

                "matches": [
                    "countdown timer"
                ],

                "evidence":
                    countdown_evidence,

                "explanation":
                    "A countdown or remaining-time indicator "
                    "may create time pressure."
            })

    # ========================================================
    # DOM FEATURES
    # ========================================================

    checkboxes = page.get(
        "checkboxes",
        0
    )

    forms = page.get(
        "forms",
        0
    )

    try:

        checkboxes = int(
            checkboxes
        )

    except (
        TypeError,
        ValueError
    ):

        checkboxes = 0

    try:

        forms = int(
            forms
        )

    except (
        TypeError,
        ValueError
    ):

        forms = 0

    # ========================================================
    # PRESELECTION
    # ========================================================

    addon_words = [
        "protection",
        "insurance",
        "premium",
        "warranty"
    ]

    has_addon_language = any(
        word in detection_text
        for word in addon_words
    )

    if (
        checkboxes > 0
        and has_addon_language
    ):

        existing = any(
            d["pattern"] ==
            "preselection"
            for d in detections
        )

        if not existing:

            addon_evidence = (
                find_addon_evidence(
                    original_text,
                    text_blocks
                )
            )

            detections.append({

                "pattern":
                    "preselection",

                "confidence":
                    85,

                "matches": [
                    "checkbox + add-on language"
                ],

                "evidence":
                    addon_evidence,

                "explanation":
                    "A checkbox appears alongside optional "
                    "add-on or protection language."
            })

        else:

            for detection in detections:

                if (
                    detection["pattern"]
                    == "preselection"
                ):

                    precise_evidence = (
                        find_addon_evidence(
                            original_text,
                            text_blocks
                        )
                    )

                    if precise_evidence:

                        detection[
                            "evidence"
                        ] = precise_evidence

    # ========================================================
    # FORCED ACTION
    # ========================================================

    forced_words = [
        "required",
        "mandatory",
        "must",
        "sign up to continue",
        "login to continue",
        "continue to checkout",
        "complete registration"
    ]

    has_forced_language = any(
        word in detection_text
        for word in forced_words
    )

    if (
        forms > 0
        and has_forced_language
    ):

        existing = any(
            d["pattern"] ==
            "forced_action"
            for d in detections
        )

        if not existing:

            forced_matches = [
                keyword
                for keyword in forced_words
                if keyword in detection_text
            ]

            forced_evidence = (
                find_best_evidence(
                    original_text,
                    text_blocks,
                    forced_matches
                )
            )

            detections.append({

                "pattern":
                    "forced_action",

                "confidence":
                    80,

                "matches":
                    forced_matches,

                "evidence":
                    forced_evidence,

                "explanation":
                    "A form appears to require an action "
                    "before the user can continue."
            })

    # ========================================================
    # CLEAN EVIDENCE
    # ========================================================

    for detection in detections:

        if "evidence" not in detection:

            detection[
                "evidence"
            ] = []

        if not isinstance(
            detection["evidence"],
            list
        ):

            detection[
                "evidence"
            ] = [
                str(
                    detection[
                        "evidence"
                    ]
                )
            ]

        cleaned_evidence = []

        for item in detection[
            "evidence"
        ]:

            item = re.sub(
                r"\s+",
                " ",
                str(item)
            ).strip()

            if not item:
                continue

            if item not in cleaned_evidence:

                cleaned_evidence.append(
                    item
                )

        detection[
            "evidence"
        ] = cleaned_evidence[:5]

    # ========================================================
    # RISK SCORE
    # ========================================================

    if not detections:

        risk_score = 0

    else:

        total = 0

        for detection in detections:

            pattern = detection[
                "pattern"
            ]

            weight = PATTERNS.get(
                pattern,
                {}
            ).get(
                "weight",
                10
            )

            total += (
                detection[
                    "confidence"
                ]
                * weight
                / 100
            )

        max_possible = sum(
            config["weight"]
            for config in PATTERNS.values()
        )

        if max_possible > 0:

            risk_score = (
                total /
                max_possible
            ) * 100

        else:

            risk_score = 0

        pattern_bonus = min(
            len(detections) * 3,
            15
        )

        risk_score += (
            pattern_bonus
        )

        risk_score = min(
            risk_score,
            100
        )

    # ========================================================
    # RISK LEVEL
    # ========================================================

    if risk_score >= 70:

        risk_level = "HIGH"

    elif risk_score >= 40:

        risk_level = "MEDIUM"

    elif risk_score > 0:

        risk_level = "LOW"

    else:

        risk_level = "SAFE"

    # ========================================================
    # FINAL RESULT
    # ========================================================

    return {

        "risk_score":
            round(
                risk_score,
                2
            ),

        "risk_level":
            risk_level,

        "detections":
            detections,

        "total_patterns":
            len(detections)
    }