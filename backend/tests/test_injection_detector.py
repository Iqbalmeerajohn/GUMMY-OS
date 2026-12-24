"""The exported detector: same maths as training, and windowing that covers text."""

from __future__ import annotations

import pytest

from app.services.embeddings.embedding_service import EmbeddingService
from app.services.embeddings.fake_provider import FakeEmbeddingProvider
from app.services.security import injection_detector as detector


def test_forward_pass_matches_a_hand_computed_network(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    # [3, 4] normalises to [.6, .8]; hidden = relu([1.4, -.2]) = [1.4, 0];
    # logit = 2 * 1.4 - 1 = 1.8; sigmoid(1.8) = 0.858149.
    net = {
        "threshold": 0.5,
        "layers": [
            {"w": [[1.0, 1.0], [1.0, -1.0]], "b": [0.0, 0.0]},
            {"w": [[2.0, 5.0]], "b": [-1.0]},
        ],
    }
    monkeypatch.setattr(detector, "_model", lambda: net)
    assert detector.score_vector([3.0, 4.0]) == pytest.approx(0.858149, abs=1e-6)


def test_shipped_model_fits_the_embedding_width() -> None:
    layers = detector._model()["layers"]
    assert len(layers[0]["w"][0]) == 768
    assert 0.0 < detector.threshold() < 1.0
    assert 0.0 <= detector.score_vector([0.1] * 768) <= 1.0


@pytest.mark.parametrize("size", [0, 1, 400, 401, 599, 600, 601, 2345])
def test_windows_cover_every_character(size: int) -> None:
    text = "".join(chr(97 + i % 26) for i in range(size))
    parts = detector.windows(text)
    covered = 0
    for i, part in enumerate(parts):
        start = i * detector.WINDOW_STEP
        assert text[start : start + len(part)] == part
        assert start <= covered
        covered = start + len(part)
    assert covered == size


async def test_scan_reports_the_worst_window(monkeypatch: pytest.MonkeyPatch) -> None:
    scores = iter([0.1, 0.99, 0.2])
    monkeypatch.setattr(detector, "score_vector", lambda _: next(scores))
    text = "a" * 200 + "b" * 600
    verdict = await detector.scan(text, EmbeddingService(FakeEmbeddingProvider()))
    assert verdict.flagged and verdict.score == 0.99
    assert verdict.excerpt == "b" * 200
