# Evaluations

Scoring is split in two:

- **Deterministic** (`backend/src/ingredia/evaluation.py`, unit tested): precision, recall, F1, plural-tolerant name matching, citation validity.
- **Probabilistic** (`backend/evals/run_evals.py`): runs real model calls on the cases in `backend/evals/cases.json` and prints a table. It needs `OPENAI_API_KEY` and makes one model call per case. Run it with `make eval`.

## Results

Text-ingredient parsing, `gpt-5.4-mini` (the default), 8 cases, 2026-12-13:

| Metric | Value |
|---|---|
| Mean F1 | 1.000 |
| Perfect cases | 8 / 8 |

## How to read these numbers

- **8 cases is a smoke test.** A perfect score here does not show the parser is accurate on real kitchens.
- **The first run scored 0.958.** The miss was a scoring bug: `canned tomatoes` did not match `canned tomato`. The fix is in `canonical()` and has unit tests. The score was not tuned to the model output, but the case set is small, so treat 1.000 as "works on these cases".
- **Not measured yet:**
  - Image detection (no labelled fridge or pantry photos yet).
  - Recipe quality and citation validity from live search. The citation rules are tested with fake models only.
  - Other models. Switch models with `CHEF_MODEL` and `VISION_MODEL`, then rerun `make eval`.

## Model choice

`gpt-5.4-nano` and `gpt-5.4-mini` both returned correct structured output for a live text-parse check and accepted an image request. `gpt-5-nano`, the course default, returns HTTP 404 ("deprecated") on the current API, so it is not used.

Choose `gpt-5.4-mini` for quality. Try `gpt-5.4-nano` when cost matters, and compare with `make eval` before switching.

## Adding cases

Add objects to `text_cases` in `backend/evals/cases.json`:

```json
{"input": "free text from a user", "expected": ["canonical", "names"]}
```

Names match after lowercasing and removing simple plurals (`eggs` → `egg`, `tomatoes` → `tomato`).
