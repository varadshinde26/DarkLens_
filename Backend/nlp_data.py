"""Build the 4-class NLP dataset (Neutral / Scarcity / Urgency / Confirmshaming).

Source of truth: dataset/dataset.tsv (ec-darkpattern style, binary label plus
'Pattern Category').  Mapping decisions (documented in docs/NLP_DATA.md):

* Neutral         <- label 0 rows
* Scarcity        <- category 'Scarcity'
* Urgency         <- category 'Urgency'
* Confirmshaming  <- category 'Misdirection' rows whose text is a decline /
                     guilt-trip phrase (regex below).  The raw dataset has no
                     Confirmshaming column, so this is a heuristic selection.
* Other categories (Social Proof, Obstruction, Sneaking, Forced Action, other
  Misdirection) are NOT in the approved 4-class scope and are excluded rather
  than mislabelled as Neutral.

Authored examples (nlp_authored.py) are added to the TRAIN split only.
Validation and test splits contain dataset rows only, so reported metrics are
not inflated by hand-written text.
"""
from __future__ import annotations

import re
from pathlib import Path

import pandas as pd
from sklearn.model_selection import train_test_split

from text_utils import normalize_key

BASE = Path(__file__).resolve().parent
DATASET_TSV = BASE / "dataset" / "dataset.tsv"
CLASSES = ["Neutral", "Scarcity", "Urgency", "Confirmshaming"]
MAX_CHARS = 200
SEED = 42

CONFIRMSHAME_RE = re.compile(
    r"\b(no,? thanks?|no thank you|i (do not|don[’']t|dont) (like|want|need|care)|"
    r"i[’']d rather|i prefer to pay|i hate|not interested in saving|"
    r"i[’']ll (pay full|miss)|maybe later,? i)\b",
    re.IGNORECASE,
)


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", str(s).replace("’", "'")).strip()


def load_dataset_rows() -> pd.DataFrame:
    raw = pd.read_csv(DATASET_TSV, sep="\t")
    rows = []
    for text, label, cat in zip(raw["text"], raw["label"], raw["Pattern Category"]):
        text = _clean(text)
        if not text or len(text) > MAX_CHARS:
            continue
        if label == 0:
            cls = "Neutral"
        elif cat == "Scarcity":
            cls = "Scarcity"
        elif cat == "Urgency":
            cls = "Urgency"
        elif cat == "Misdirection" and CONFIRMSHAME_RE.search(text):
            cls = "Confirmshaming"
        else:
            continue
        rows.append((text, cls, "dataset"))
    df = pd.DataFrame(rows, columns=["text", "label", "source"])
    df["key"] = df["text"].map(normalize_key)
    # De-duplicate on normalised text; drop keys that carry conflicting labels.
    conflict = df.groupby("key")["label"].nunique()
    df = df[~df["key"].isin(conflict[conflict > 1].index)]
    return df.drop_duplicates("key").reset_index(drop=True)


def build_splits():
    """Return (train, val, test, report) DataFrames / dict."""
    from nlp_authored import AUTHORED_TRAIN

    df = load_dataset_rows()
    train, rest = train_test_split(
        df, test_size=0.20, random_state=SEED, stratify=df["label"]
    )
    val, test = train_test_split(
        rest, test_size=0.50, random_state=SEED, stratify=rest["label"]
    )
    auth = pd.DataFrame(AUTHORED_TRAIN, columns=["text", "label"])
    auth["source"] = "authored"
    auth["key"] = auth["text"].map(normalize_key)
    heldout = set(val["key"]) | set(test["key"])
    auth = auth[~auth["key"].isin(heldout)]  # never leak into val/test
    train = pd.concat([train, auth], ignore_index=True).drop_duplicates("key")
    report = {
        "dataset_rows_after_cleaning": int(len(df)),
        "class_counts_dataset": df["label"].value_counts().to_dict(),
        "train": train["label"].value_counts().to_dict(),
        "val": val["label"].value_counts().to_dict(),
        "test": test["label"].value_counts().to_dict(),
        "authored_in_train": int((train["source"] == "authored").sum()),
        "overlap_train_test": len(set(train["key"]) & set(test["key"])),
        "overlap_train_val": len(set(train["key"]) & set(val["key"])),
    }
    return train, val, test, report


if __name__ == "__main__":
    import json

    *_, rep = build_splits()
    print(json.dumps(rep, indent=2))
