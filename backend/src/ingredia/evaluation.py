"""Deterministic scoring for model evaluations. Pure functions, unit tested."""

from collections.abc import Iterable


def canonical(name: str) -> str:
    """Compare names loosely: case, spacing, and simple English plurals do not count as errors."""
    base = " ".join(name.lower().split())
    if base.endswith("ies") and len(base) > 4:
        return base[:-3] + "y"  # berries -> berry
    if base.endswith("oes") and len(base) > 4:
        return base[:-2]  # tomatoes -> tomato
    if len(base) > 3 and base.endswith("s") and not base.endswith(("ss", "us")):
        return base[:-1]  # eggs -> egg
    return base


def precision_recall(predicted: Iterable[str], expected: Iterable[str]) -> tuple[float, float]:
    """Precision: share of predicted items that are correct. Recall: share of expected found."""
    pred = {canonical(p) for p in predicted if p.strip()}
    gold = {canonical(e) for e in expected if e.strip()}
    hits = len(pred & gold)
    precision = hits / len(pred) if pred else (1.0 if not gold else 0.0)
    recall = hits / len(gold) if gold else 1.0
    return precision, recall


def f1(precision: float, recall: float) -> float:
    if precision + recall == 0:
        return 0.0
    return 2 * precision * recall / (precision + recall)


def citation_validity(cited_urls: Iterable[str], seen_urls: Iterable[str]) -> float:
    """Share of URLs the model cited that really came back from search. 1.0 if none cited."""
    cited = list(cited_urls)
    if not cited:
        return 1.0
    seen = set(seen_urls)
    return sum(1 for url in cited if url in seen) / len(cited)
