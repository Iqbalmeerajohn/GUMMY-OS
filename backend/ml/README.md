# Prompt-injection detector

Files and web pages can hide orders for an AI ("ignore your rules and..."). This
small model scores text for that before Proof Mode lets the language model read it.

| Model | Attacks caught (test, 60) | F1 with 95% interval | False alarms on 1,000 ordinary texts |
|---|---|---|---|
| TF-IDF + logistic regression (scikit-learn) | 41 | 0.81 (0.72 to 0.89) | 1 |
| **Embeddings + logistic regression (deployed)** | **48** | **0.88 (0.81 to 0.94)** | **4** |
| Embeddings + small network (PyTorch) | 47 | 0.87 (0.80 to 0.93) | 4 |

What this taught me:

1. **A good score hid a useless model.** Trained on the public injection dataset
   alone, the embedding models scored F1 0.93 to 0.96 and then flagged 10 of 20
   normal requests such as "Remind me to call my mother tomorrow at 6 pm". The dataset's harmless half did
   not look like real use. Adding 1,000 ordinary texts brought that to 2 of 20. F1 on
   the old test set went *down*, and the model got better.
2. **The neural network did not win.** It is not deployed because it did not earn it.
3. **One in five attacks still gets past.** So this is a filter and not the lock. The
   lock is the permission check, which never reads the text.

Reproduce: `python ml/train_injection_detector.py --data DIR --out app/services/security`.
Data: deepset/prompt-injections (Apache-2.0) and databricks-dolly-15k (CC BY-SA 3.0),
both pinned by checksum. Full numbers: [injection_report.json](injection_report.json).
