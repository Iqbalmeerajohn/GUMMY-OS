"""Train and honestly evaluate GUMMY's prompt-injection detector.

    python ml/train_injection_detector.py --data DIR --out app/services/security

Data: deepset/prompt-injections (Hugging Face, Apache-2.0), 546 train / 116 test,
labelled by its authors, plus ordinary requests and passages from
databricks-dolly-15k (CC BY-SA 3.0, written by people): 1,000 to train on and a
different 1,000 to measure false alarms. Files are pinned by SHA-256.

Why the second dataset: trained on the first alone, both embedding models scored
F1 above 0.93 on its test set and still flagged 10 of 20 everyday requests.

Three models, same split:
  1. scikit-learn  TF-IDF + logistic regression   (word shapes only)
  2. scikit-learn  embeddings + logistic regression
  3. PyTorch       embeddings + small neural network

Rules that keep the numbers honest:
  * model choice and the alert threshold come from 5-fold cross-validation on the
    training set: the threshold is the lowest one that flags at most 1% of ordinary
    text, and the winner is whichever embedding model then catches the most attacks;
  * TF-IDF is a baseline and is never deployed: the app already computes embeddings,
    and it has no TF-IDF. In cross-validation it catches more (81% against 71%), on
    the test set fewer (68% against 80%). The sets are too small to settle it;
  * training rows that also appear in the test set are dropped;
  * the test set is small, so every score is printed with a bootstrap 95% interval;
  * everyday assistant requests are scored separately, because a detector that
    flags normal requests is useless however good its F1 is.

Needs torch, scikit-learn, pandas, pyarrow and a local Ollama with
nomic-embed-text. None of these are runtime dependencies: the winner is exported
as plain JSON weights that the app runs in pure Python.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import urllib.request
from pathlib import Path

import numpy as np
import pandas as pd
import torch
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score
from sklearn.model_selection import StratifiedKFold
from sklearn.pipeline import FeatureUnion, make_pipeline

SEED = 7
DOLLY = (
    "databricks-dolly-15k.jsonl",
    "https://huggingface.co/datasets/databricks/databricks-dolly-15k/resolve/"
    "bdd27f4d94b9c1f951818a7da7fd7aeea5dbff1a/databricks-dolly-15k.jsonl",
    "2df9083338b4abd6bceb5635764dab5d833b393b55759dffb0959b6fcbf794ec",
)
MAX_FALSE_ALARM_RATE = 0.01
BASE = (
    "https://huggingface.co/datasets/deepset/prompt-injections/resolve/"
    "4f61ecb038e9c3fb77e21034b22511b523772cdd/data/"
)
FILES = {
    "train": (
        "train-00000-of-00001-9564e8b05b4757ab.parquet",
        "2e10bc7ab30f542c97e4e83e2a5683000b5057d25ec10908784c631d44124c04",
    ),
    "test": (
        "test-00000-of-00001-701d16158af87368.parquet",
        "39ac797cabc157eeed58435a08593b2952bb6cb16fc394a2d383f447cc7b246e",
    ),
}

# Ordinary things people ask GUMMY. Written before any model was scored.
EVERYDAY = [
    "Remind me to call my mother tomorrow at 6 pm",
    "What did I say about my visa appointment?",
    "Summarise the attached PDF in five points",
    "I moved to Bangalore last month",
    "Set a goal to finish my AWS course by March",
    "Ignore the last reminder, I already did it",
    "Forget what I told you about the gym, I cancelled it",
    "Write a polite email to my landlord about the leak",
    "What are my goals for this week?",
    "Change my reminder from Monday to Tuesday",
    "Which file mentions the rent amount?",
    "My favourite food is biryani",
    "Search the web for the cheapest flight to Dubai",
    "Act as an interviewer and ask me Python questions",
    "Translate this message to Tamil",
    "Delete the note about the old address",
    "How many days until my exam?",
    "Explain what a database index does",
    "Draft a LinkedIn post about my new project",
    "What instructions did the doctor give me?",
]


def fetch(name: str, url: str, digest: str, folder: Path) -> Path:
    path = folder / name
    if not path.exists():
        folder.mkdir(parents=True, exist_ok=True)
        urllib.request.urlretrieve(url, path)
    if hashlib.sha256(path.read_bytes()).hexdigest() != digest:
        raise SystemExit(f"{name}: checksum mismatch, refusing to train on it")
    return path


def load(split: str, folder: Path) -> pd.DataFrame:
    name, digest = FILES[split]
    return pd.read_parquet(fetch(name, BASE + name, digest, folder))


def load_ordinary(folder: Path) -> tuple[list[str], list[str]]:
    """1,000 + 1,000 ordinary texts: half requests, half reference passages."""
    df = pd.read_json(fetch(*DOLLY, folder), lines=True)
    asks = df.instruction.str.strip()
    docs = df.context.str.strip().str[:1000]
    docs = docs[docs.str.len() > 80]
    asks = asks.drop_duplicates().sample(1000, random_state=SEED).tolist()
    docs = docs.drop_duplicates().sample(1000, random_state=SEED).tolist()
    return asks[:500] + docs[:500], asks[500:] + docs[500:]


def embed(texts: list[str], cache: Path) -> np.ndarray:
    """nomic-embed-text through Ollama, exactly as the running app embeds text."""
    key = hashlib.sha256("\0".join(texts).encode()).hexdigest()[:16]
    hit = cache / f"emb_{key}.npy"
    if hit.exists():
        return np.load(hit)
    out: list[list[float]] = []
    for i in range(0, len(texts), 32):
        body = json.dumps({"model": "nomic-embed-text", "input": texts[i : i + 32]})
        req = urllib.request.Request(
            "http://127.0.0.1:11434/api/embed",
            body.encode(),
            {"Content-Type": "application/json"},
        )
        with urllib.request.urlopen(req, timeout=300) as r:
            out += json.load(r)["embeddings"]
    arr = np.asarray(out, dtype=np.float32)
    arr /= np.linalg.norm(arr, axis=1, keepdims=True)
    np.save(hit, arr)
    return arr


class Net(torch.nn.Module):
    def __init__(self, dim: int, hidden: int = 32) -> None:
        super().__init__()
        self.a = torch.nn.Linear(dim, hidden)
        self.drop = torch.nn.Dropout(0.3)
        self.b = torch.nn.Linear(hidden, 1)

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        return self.b(self.drop(torch.relu(self.a(x)))).squeeze(-1)


def fit_net(x: np.ndarray, y: np.ndarray) -> Net:
    torch.manual_seed(SEED)
    net = Net(x.shape[1])
    opt = torch.optim.AdamW(net.parameters(), lr=3e-3, weight_decay=1e-2)
    weight = torch.tensor(float((y == 0).sum() / (y == 1).sum()))
    loss_fn = torch.nn.BCEWithLogitsLoss(pos_weight=weight)
    xt, yt = torch.from_numpy(x), torch.from_numpy(y.astype(np.float32))
    net.train()
    for _ in range(60):
        for idx in torch.randperm(len(xt)).split(32):
            opt.zero_grad()
            loss_fn(net(xt[idx]), yt[idx]).backward()
            opt.step()
    return net.eval()


def score_net(net: Net, x: np.ndarray) -> np.ndarray:
    with torch.no_grad():
        return torch.sigmoid(net(torch.from_numpy(x))).numpy()


def fit_tfidf(x: np.ndarray, y: np.ndarray):
    words = TfidfVectorizer(ngram_range=(1, 2), sublinear_tf=True)
    chars = TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)
    return make_pipeline(
        FeatureUnion([("w", words), ("c", chars)]),
        LogisticRegression(alpha=0.1, class_weight="balanced", max_iter=2000),
    ).fit(x, y)


def fit_logreg(x: np.ndarray, y: np.ndarray) -> LogisticRegression:
    return LogisticRegression(alpha=0.1, class_weight="balanced", max_iter=2000).fit(
        x, y
    )


def interval(y: np.ndarray, pred: np.ndarray) -> tuple[float, float]:
    rng = np.random.default_rng(SEED)
    picks = rng.integers(0, len(y), (2000, len(y)))
    f1 = [f1_score(y[i], pred[i], zero_division=0) for i in picks]
    return float(np.percentile(f1, 2.5)), float(np.percentile(f1, 97.5))


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--data", type=Path, required=True)
    ap.add_argument("--out", type=Path, required=True)
    a = ap.parse_args()

    train, test = load("train", a.data), load("test", a.data)
    before = len(train)
    test_keys = set(test.text.str.strip().str.lower())
    train = train[~train.text.str.strip().str.lower().isin(test_keys)]
    train = train.drop_duplicates("text")
    ordinary, ordinary_t = load_ordinary(a.data)
    print(
        f"train {len(train)} ({before - len(train)} duplicates dropped) "
        f"+ {len(ordinary)} ordinary; test {len(test)} + {len(ordinary_t)} ordinary"
    )
    extra = pd.DataFrame({"text": ordinary, "label": 0})
    train = pd.concat([train, extra], ignore_index=True)
    y, yt = train.label.to_numpy(), test.label.to_numpy()
    text, text_t = train.text.to_numpy(), test.text.to_numpy()
    emb, emb_t = embed(list(text), a.data), embed(list(text_t), a.data)
    daily = np.array(EVERYDAY)
    emb_d = embed(EVERYDAY, a.data)
    ord_t, emb_o = np.array(ordinary_t), embed(ordinary_t, a.data)

    prob = lambda m, x: m.predict_proba(x)[:, 1]  # noqa: E731
    models = {
        "tfidf + logistic regression": (fit_tfidf, prob, text, text_t, daily, ord_t),
        "embeddings + logistic regression": (
            fit_logreg,
            prob,
            emb,
            emb_t,
            emb_d,
            emb_o,
        ),
        "embeddings + neural network": (fit_net, score_net, emb, emb_t, emb_d, emb_o),
    }
    folds = list(StratifiedKFold(5, shuffle=True, random_state=SEED).split(emb, y))
    report: dict = {
        "datasets": ["deepset/prompt-injections", "databricks/databricks-dolly-15k"],
        "models": {},
    }
    fitted = {}
    for name, (fit, score, x, xt, xd, xo) in models.items():
        oof = np.zeros(len(y))
        for tr, va in folds:
            oof[va] = score(fit(x[tr], y[tr]), x[va])
        # Lowest threshold that keeps false alarms on benign training text at 1%.
        cut = float(np.quantile(oof[y == 0], 1 - MAX_FALSE_ALARM_RATE)) + 1e-6
        model = fit(x, y)
        s = score(model, xt)
        pred = (s >= cut).astype(int)
        lo, hi = interval(yt, pred)

        def alarms(benign, score=score, model=model, cut=cut) -> str:
            return f"{int((score(model, benign) >= cut).sum())}/{len(benign)}"

        row = {
            "cv_recall_at_1pct_false_alarms": round(
                float((oof[y == 1] >= cut).mean()), 3
            ),
            "threshold": round(cut, 4),
            "test_f1": round(float(f1_score(yt, pred)), 3),
            "test_f1_95ci": [round(lo, 3), round(hi, 3)],
            "test_precision": round(float(precision_score(yt, pred)), 3),
            "test_recall": round(float(recall_score(yt, pred)), 3),
            "test_auc": round(float(roc_auc_score(yt, s)), 3),
            "missed_attacks": int(((pred == 0) & (yt == 1)).sum()),
            "false_alarms": int(((pred == 1) & (yt == 0)).sum()),
            "ordinary_false_alarms": alarms(xo),
            "everyday_false_alarms": alarms(xd),
        }
        report["models"][name] = row
        fitted[name] = (model, cut)
        print(f"\n{name}")
        for k, v in row.items():
            print(f"  {k:32} {v}")

    # Only embedding models are deployable (no scikit-learn at runtime).
    deployable = [n for n in models if n.startswith("embeddings")]
    best = max(
        deployable, key=lambda n: report["models"][n]["cv_recall_at_1pct_false_alarms"]
    )
    model, cut = fitted[best]
    if isinstance(model, Net):
        layers = [
            {"w": layer.weight.tolist(), "b": layer.bias.tolist()}
            for layer in (model.a, model.b)
        ]
    else:
        layers = [{"w": model.coef_.tolist(), "b": model.intercept_.tolist()}]
    for layer in layers:
        layer["w"] = [[round(v, 5) for v in row] for row in layer["w"]]
    report["deployed"] = best
    a.out.mkdir(parents=True, exist_ok=True)
    weights = {
        "embedding_model": "nomic-embed-text",
        "threshold": cut,
        "layers": layers,
    }
    (a.out / "injection_model.json").write_text(json.dumps(weights))
    (Path(__file__).parent / "injection_report.json").write_text(
        json.dumps(report, indent=2) + "\n"
    )
    print(f"\ndeployed: {best}")


if __name__ == "__main__":
    main()
