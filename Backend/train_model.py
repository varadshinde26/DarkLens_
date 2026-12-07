import pandas as pd

from sklearn.model_selection import train_test_split
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import (
    accuracy_score,
    precision_score,
    recall_score,
    f1_score,
    classification_report,
    confusion_matrix
)

import joblib


# ============================================================
# CONFIGURATION
# ============================================================

DATASET_FILE = (
    "dataset/darklens_features.csv"
)

MODEL_FILE = (
    "darklens_model.pkl"
)


# ============================================================
# LOAD DATASET
# ============================================================

print("Loading feature dataset...")

df = pd.read_csv(
    DATASET_FILE
)

print(
    f"Loaded {len(df)} samples."
)


# ============================================================
# FEATURE COLUMNS
# ============================================================

FEATURE_COLUMNS = [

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

    "character_count"

]


# ============================================================
# INPUT / TARGET
# ============================================================

X = df[
    FEATURE_COLUMNS
]

y = df[
    "label"
]


# ============================================================
# CHECK CLASS DISTRIBUTION
# ============================================================

print()
print("Class distribution:")

print(
    y.value_counts()
)

print()

print(
    "Class percentages:"
)

print(
    y.value_counts(
        normalize=True
    ) * 100
)


# ============================================================
# TRAIN / TEST SPLIT
# ============================================================

X_train, X_test, y_train, y_test = train_test_split(

    X,

    y,

    test_size=0.20,

    random_state=42,

    stratify=y

)


print()
print(
    f"Training samples: {len(X_train)}"
)

print(
    f"Testing samples: {len(X_test)}"
)


# ============================================================
# RANDOM FOREST
# ============================================================

print()
print(
    "Training Random Forest..."
)

model = RandomForestClassifier(

    n_estimators=200,

    random_state=42,

    class_weight="balanced",

    n_jobs=-1

)


model.fit(
    X_train,
    y_train
)


# ============================================================
# PREDICTION
# ============================================================

y_pred = model.predict(
    X_test
)


# ============================================================
# METRICS
# ============================================================

accuracy = accuracy_score(
    y_test,
    y_pred
)

precision = precision_score(
    y_test,
    y_pred,
    zero_division=0
)

recall = recall_score(
    y_test,
    y_pred,
    zero_division=0
)

f1 = f1_score(
    y_test,
    y_pred,
    zero_division=0
)


# ============================================================
# RESULTS
# ============================================================

print()
print("=" * 60)

print(
    "DARKLENS ML MODEL RESULTS"
)

print("=" * 60)

print(
    f"Accuracy  : {accuracy:.4f}"
)

print(
    f"Precision : {precision:.4f}"
)

print(
    f"Recall    : {recall:.4f}"
)

print(
    f"F1 Score  : {f1:.4f}"
)


# ============================================================
# CLASSIFICATION REPORT
# ============================================================

print()
print(
    "Classification Report:"
)

print(
    classification_report(
        y_test,
        y_pred,
        target_names=[
            "Not Dark Pattern",
            "Dark Pattern"
        ],
        zero_division=0
    )
)


# ============================================================
# CONFUSION MATRIX
# ============================================================

print()
print(
    "Confusion Matrix:"
)

print(
    confusion_matrix(
        y_test,
        y_pred
    )
)


# ============================================================
# FEATURE IMPORTANCE
# ============================================================

print()
print(
    "Feature Importance:"
)

importance = pd.DataFrame({

    "feature":
        FEATURE_COLUMNS,

    "importance":
        model.feature_importances_

})

importance = importance.sort_values(
    "importance",
    ascending=False
)

print(
    importance.to_string(
        index=False
    )
)


# ============================================================
# SAVE MODEL
# ============================================================

joblib.dump(
    model,
    MODEL_FILE
)

print()
print(
    f"Model saved to: {MODEL_FILE}"
)

print()
print(
    "Training completed successfully."
)