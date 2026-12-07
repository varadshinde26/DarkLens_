import pandas as pd

from feature_extractor import extract_features


# ============================================================
# CONFIGURATION
# ============================================================

INPUT_FILE = "dataset/dataset.tsv"

OUTPUT_FILE = "dataset/darklens_features.csv"


# ============================================================
# LOAD DATASET
# ============================================================

print("Loading dataset...")

df = pd.read_csv(
    INPUT_FILE,
    sep="\t"
)

print(
    f"Loaded {len(df)} samples."
)


# ============================================================
# CHECK REQUIRED COLUMNS
# ============================================================

required_columns = [
    "page_id",
    "text",
    "label",
    "Pattern Category"
]

for column in required_columns:

    if column not in df.columns:

        raise ValueError(
            f"Missing required column: {column}"
        )


# ============================================================
# EXTRACT DARKLENS FEATURES
# ============================================================

feature_rows = []

print(
    "Extracting DarkLens features..."
)


for index, row in df.iterrows():

    page = {

        "text":
            str(row["text"]),

        # Dataset contains text only,
        # therefore DOM values are zero.

        "buttons": 0,

        "links": 0,

        "forms": 0,

        "inputs": 0,

        "checkboxes": 0

    }

    features = extract_features(
        page
    )

    features["page_id"] = row[
        "page_id"
    ]

    features["label"] = row[
        "label"
    ]

    features["pattern_category"] = row[
        "Pattern Category"
    ]

    feature_rows.append(
        features
    )


# ============================================================
# CREATE DATAFRAME
# ============================================================

features_df = pd.DataFrame(
    feature_rows
)


# ============================================================
# REORDER COLUMNS
# ============================================================

columns = [

    "page_id",

    "urgency_keyword_count",

    "scarcity_keyword_count",

    "confirmshaming_keyword_count",

    "promotional_keyword_count",

    "addon_keyword_count",

    "countdown_present",

    "button_count",

    "link_count",

    "form_count",

    "input_count",

    "checkbox_count",

    "checkbox_addon_signal",

    "form_required_signal",

    "word_count",

    "character_count",

    "label",

    "pattern_category"

]

features_df = features_df[
    columns
]


# ============================================================
# SAVE
# ============================================================

features_df.to_csv(
    OUTPUT_FILE,
    index=False
)


print()
print(
    "Feature extraction completed."
)

print(
    f"Saved to: {OUTPUT_FILE}"
)

print(
    f"Rows: {len(features_df)}"
)

print(
    f"Columns: {len(features_df.columns)}"
)