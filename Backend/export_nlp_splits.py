"""Write the exact train/val/test splits used by train_nlp.py to dataset/nlp/*.csv
so DistilRoBERTa (train_distilroberta.py) is trained and scored on identical data."""
from pathlib import Path
from nlp_data import build_splits
out = Path(__file__).resolve().parent / "dataset" / "nlp"; out.mkdir(parents=True, exist_ok=True)
train, val, test, rep = build_splits()
for name, df in (("train", train), ("val", val), ("test", test)):
    df[["text", "label", "source"]].to_csv(out / f"{name}.csv", index=False)
print({k: len(v) for k, v in (("train", train), ("val", val), ("test", test))}, rep["class_counts_dataset"])
