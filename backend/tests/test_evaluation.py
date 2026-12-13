import pytest

from ingredia.evaluation import canonical, citation_validity, f1, precision_recall


def test_canonical_ignores_case_spacing_and_plural() -> None:
    assert canonical("  Eggs ") == "egg"
    assert canonical("Chicken  Thigh") == "chicken thigh"
    assert canonical("gas") == "gas"  # short words keep their 's'
    assert canonical("tomatoes") == canonical("tomato")
    assert canonical("berries") == canonical("berry")
    assert canonical("hummus") == "hummus"  # '-us' and '-ss' words are not plurals
    assert canonical("asparagus") == "asparagus"


@pytest.mark.parametrize(
    ("predicted", "expected", "precision", "recall"),
    [
        (["chicken", "rice"], ["chicken", "rice"], 1.0, 1.0),
        (["chicken", "tofu"], ["chicken", "rice"], 0.5, 0.5),
        (["chicken", "rice", "salt"], ["chicken", "rice"], 2 / 3, 1.0),
        (["eggs"], ["egg", "milk"], 1.0, 0.5),
        ([], ["rice"], 0.0, 0.0),
        ([], [], 1.0, 1.0),
        (["rice"], [], 0.0, 1.0),
    ],
)
def test_precision_recall(
    predicted: list[str], expected: list[str], precision: float, recall: float
) -> None:
    p, r = precision_recall(predicted, expected)
    assert p == pytest.approx(precision)
    assert r == pytest.approx(recall)


def test_f1_zero_when_both_zero() -> None:
    assert f1(0.0, 0.0) == 0.0
    assert f1(1.0, 1.0) == 1.0


def test_citation_validity_counts_only_seen_urls() -> None:
    cited = ["https://a.example", "https://invented.example"]
    assert citation_validity(cited, ["https://a.example"]) == 0.5
    assert citation_validity([], ["https://a.example"]) == 1.0
