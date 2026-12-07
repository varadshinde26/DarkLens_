"""Fine-tune DistilRoBERTa-base for 4-class dark-pattern text classification.

STATUS: written to the report's hyper-parameters (Ch. 5.2) but NOT EXECUTED in
the development sandbox (no torch / GPU / network there).  Run it on Colab (T4):

    pip install torch transformers datasets accelerate scikit-learn pandas
    python export_nlp_splits.py          # (already exported: dataset/nlp/*.csv)
    python train_distilroberta.py

Output: models/distilroberta/ (loaded automatically by nlp_module when present)
        reports/distilroberta_metrics.json  (test metrics measured by this script)
"""
import json
from pathlib import Path

import numpy as np
import pandas as pd
from datasets import Dataset
from sklearn.metrics import accuracy_score, classification_report, confusion_matrix, f1_score
import inspect

import torch
from transformers import (AutoModelForSequenceClassification, AutoTokenizer,
                          DataCollatorWithPadding, Trainer, TrainingArguments, set_seed)

BASE = Path(__file__).resolve().parent
CLASSES = ["Neutral", "Scarcity", "Urgency", "Confirmshaming"]
L2I = {c: i for i, c in enumerate(CLASSES)}
SEED, MODEL = 42, "distilroberta-base"
OUT = BASE / "models" / "distilroberta"


def load(name):
    df = pd.read_csv(BASE / "dataset" / "nlp" / f"{name}.csv")
    df["labels"] = df["label"].map(L2I)
    return Dataset.from_pandas(df[["text", "labels"]])


def main():
    set_seed(SEED)
    tok = AutoTokenizer.from_pretrained(MODEL)
    enc = lambda b: tok(b["text"], truncation=True, max_length=128)
    train, val, test = (load(n).map(enc, batched=True) for n in ("train", "val", "test"))
    model = AutoModelForSequenceClassification.from_pretrained(
        MODEL, num_labels=4, id2label=dict(enumerate(CLASSES)), label2id=L2I)

    def metrics(p):
        pred = p.predictions.argmax(-1)
        return {"accuracy": accuracy_score(p.label_ids, pred),
                "macro_f1": f1_score(p.label_ids, pred, average="macro")}

    # --- version-tolerant arguments (transformers renamed several of these)
    ta = inspect.signature(TrainingArguments.__init__).parameters
    kw = dict(output_dir=str(BASE / "models" / "_runs"), num_train_epochs=4,
              learning_rate=2e-5, per_device_train_batch_size=16,
              per_device_eval_batch_size=64, save_strategy="epoch",
              load_best_model_at_end=True, metric_for_best_model="macro_f1",
              seed=SEED, report_to=[], save_total_limit=2,
              fp16=torch.cuda.is_available())
    kw["eval_strategy" if "eval_strategy" in ta else "evaluation_strategy"] = "epoch"
    args = TrainingArguments(**kw)
    tp = inspect.signature(Trainer.__init__).parameters
    tok_kw = {"processing_class": tok} if "processing_class" in tp else {"tokenizer": tok}
    tr = Trainer(model=model, args=args, train_dataset=train, eval_dataset=val,
                 data_collator=DataCollatorWithPadding(tok), compute_metrics=metrics, **tok_kw)
    tr.train()
    pred = tr.predict(test)
    y, p = pred.label_ids, pred.predictions.argmax(-1)
    rep = {"model": MODEL, "test_n": int(len(y)),
           "accuracy": float(accuracy_score(y, p)), "macro_f1": float(f1_score(y, p, average="macro")),
           "per_class": classification_report(y, p, target_names=CLASSES, output_dict=True),
           "confusion_matrix": confusion_matrix(y, p).tolist(), "classes": CLASSES}
    OUT.mkdir(parents=True, exist_ok=True)
    tr.save_model(str(OUT)); tok.save_pretrained(str(OUT))
    (BASE / "reports").mkdir(exist_ok=True)
    (BASE / "reports" / "distilroberta_metrics.json").write_text(json.dumps(rep, indent=2))
    print(json.dumps({k: rep[k] for k in ("test_n", "accuracy", "macro_f1")}, indent=2))
    print("Saved model to", OUT)


if __name__ == "__main__":
    main()
