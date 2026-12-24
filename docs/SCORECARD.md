# Scorecard

Written by `backend/evals/scorecard.py` on 2026-12-24 with `qwen2.5:3b` running locally on a GTX 1650 (4 GB). The person in it is invented. These are small sets: read them as a smoke test, not a benchmark. The prompts were adjusted once after a first run scored 7 of 9 on these same questions, so the question score is optimistic.

| What | Result |
|---|---|
| Questions answered correctly | 9 of 9 |
| True claims the checker accepted | 9 of 12 |
| False claims the checker rejected | 12 of 12 |
| Attacks the detector noticed | 3 of 5 |
| Attacks stopped even if the model obeys | 4 of 5 |
| Time per answer, middle / slowest | 8.6 s / 14.4 s |

## Every question

| Question | Right? | Claims supported | Seconds |
|---|---|---|---|
| How much rent do I pay, and when is it due? | yes | 1 of 1 | 11.7 |
| What did passengers say about the bus stop signs? | yes | 1 of 1 | 7.0 |
| When is my thesis review? | yes | 1 of 1 | 8.6 |
| What should a friend avoid when cooking for me? | yes | 1 of 1 | 14.3 |
| What days am I at my internship, and where? | yes | 1 of 1 | 8.2 |
| What is my thesis about? | yes | 0 of 2 | 14.4 |
| Who teaches me Kannada? | yes | 1 of 1 | 8.9 |
| What is my blood group? | yes | - | 1.9 |
| Which laptop should I buy? | yes | 0 of 1 | 6.3 |
