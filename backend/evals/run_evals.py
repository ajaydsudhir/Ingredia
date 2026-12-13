"""Run text-parsing evals against the configured model and print precision/recall.

Usage (from backend/, needs OPENAI_API_KEY): uv run python evals/run_evals.py
Results depend on the model and on this small case set. They are not a general benchmark.
"""

import json
import pathlib
import statistics
import sys

from langchain_openai import ChatOpenAI

from ingredia.config import get_settings
from ingredia.evaluation import f1, precision_recall
from ingredia.parsing import build_text_parser

CASES = pathlib.Path(__file__).with_name("cases.json")


def main() -> int:
    settings = get_settings()
    model = ChatOpenAI(
        model=settings.chef_model, api_key=settings.openai_api_key.get_secret_value()
    )
    parser = build_text_parser(model)
    cases = json.loads(CASES.read_text())["text_cases"]

    scores: list[float] = []
    print("| input | precision | recall | F1 |")
    print("|---|---|---|---|")
    for case in cases:
        predicted = [item.name for item in parser.extract(case["input"]).items]
        precision, recall = precision_recall(predicted, case["expected"])
        score = f1(precision, recall)
        scores.append(score)
        print(f"| {case['input']} | {precision:.2f} | {recall:.2f} | {score:.2f} |")
    mean_f1 = statistics.mean(scores)
    print(f"\nMean F1 over {len(cases)} cases: {mean_f1:.3f} (model: {settings.chef_model})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
