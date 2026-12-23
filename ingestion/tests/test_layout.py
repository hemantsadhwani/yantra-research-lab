"""Layout router: free labels and three backends behind one protocol. Offline: no key, no Ollama."""

from __future__ import annotations

import pytest

from ingestion.layout_labels import (
    LABELS,
    PageFeatures,
    derive_label,
    feature_string,
    page_features,
    synthetic_pages,
)
from ingestion.layout_router import (
    LayoutClassifier,
    LayoutVerdict,
    RulesClassifier,
    get_classifier,
    route_pages,
    slm_classifier,
)
from ingestion.state import Block, ParsedDoc


def _f(**kw) -> PageFeatures:
    base = {"doc_id": "d", "page": 1, "n_chars": 3000, "n_lines": 50, "mean_line_len": 60.0,
            "n_table_blocks": 0, "table_chars": 0, "n_images": 0, "image_px_share": 0.0,
            "n_figure_captions": 0}
    base.update(kw)
    return PageFeatures(**base)


# --- the teacher rule ------------------------------------------------------------------

@pytest.mark.parametrize("kw,label", [
    ({"n_chars": 40}, "scanned"),
    ({}, "text"),
    ({"n_table_blocks": 1, "table_chars": 1500}, "table-heavy"),
    ({"n_table_blocks": 1, "table_chars": 300}, "mixed"),
    ({"n_chars": 900, "n_figure_captions": 1}, "figure-heavy"),
    ({"n_figure_captions": 1}, "mixed"),
    ({"n_table_blocks": 1, "table_chars": 2500, "n_images": 1}, "mixed"),
])
def test_derive_label_rule(kw, label):
    assert derive_label(_f(**kw)) == label


def test_page_features_from_parsed_doc():
    doc = ParsedDoc(source_id="x", title="t", pdf_url="u", pages_processed=3, blocks=[
        Block(kind="text", text="Some prose line\nFigure 1: A chart", page=1),
        Block(kind="table", text="a | b\n1 | 2", page=2),
        Block(kind="text", text="cells", page=2),
        Block(kind="image", page=1, meta={"w": 1275, "h": 825}),
        Block(kind="image", page=1, text="captioned", meta={"thumb": "/data/x.jpg"}),
    ])
    pages = page_features(doc)
    assert [p.page for p in pages] == [1, 2, 3]            # empty page 3 still gets a record
    p1, p2, p3 = pages
    assert p1.n_figure_captions == 1 and p1.n_images == 1 and p1.image_px_share == 0.5
    assert p2.n_table_blocks == 1 and p2.table_chars == len("a | b\n1 | 2")
    assert p3.n_chars == 0 and derive_label(p3) == "scanned"
    assert "figure_captions=1" in feature_string(p1)


def test_synthetic_pages_are_deterministic_and_cover_every_class():
    a, b = synthetic_pages(), synthetic_pages()
    assert a == b and len(a) == 200
    assert {derive_label(p) for p in a} == set(LABELS)


# --- backends ----------------------------------------------------------------------------

def test_default_backend_is_rules(monkeypatch):
    monkeypatch.delenv("YANTRA_LAYOUT_BACKEND", raising=False)
    clf = get_classifier()
    assert isinstance(clf, RulesClassifier) and isinstance(clf, LayoutClassifier)
    with pytest.raises(ValueError):
        get_classifier("gpu-cluster")


def test_rules_backend_emits_valid_labels_and_flags():
    recs = route_pages(synthetic_pages(60), RulesClassifier())
    assert all(r["label"] in LABELS and r["backend"] == "rules" for r in recs)
    for r in recs:
        assert r["needs_ocr"] == (r["label"] == "scanned")
        assert r["needs_vision"] == (r["label"] == "figure-heavy")


def test_slm_backend_through_fake_provider_with_strict_schema():
    from llm_gateway import FakeProvider

    fake = FakeProvider([
        '{"label": "chart", "confidence": 0.9}',            # not a label → one repair
        LayoutVerdict(label="figure-heavy", confidence=0.8),
    ], name="ollama", model="qwen2.5:1.5b")
    d = slm_classifier(fake).classify(_f(n_chars=900, n_figure_captions=1))
    assert (d.label, d.backend, d.cost_usd) == ("figure-heavy", "slm", 0.0)
    assert fake.calls[0]["schema"] is LayoutVerdict
    assert "figure_captions=1" in fake.calls[0]["messages"][0]["content"]
    from pydantic import ValidationError

    with pytest.raises(ValidationError):
        LayoutVerdict.model_validate({"label": "text", "confidence": 0.5, "why": "x"})


def test_slm_backend_fails_clearly_when_ollama_is_down(monkeypatch):
    from llm_gateway.base import ProviderUnavailable
    from llm_gateway.ollama_provider import OllamaProvider

    clf = slm_classifier(OllamaProvider(model="qwen2.5:1.5b", host="http://127.0.0.1:9"))
    with pytest.raises(ProviderUnavailable, match="Ollama server unreachable"):
        clf.classify(_f())                                 # no silent fallback to rules


def test_layout_eval_harness_runs_offline(tmp_path, capsys):
    from eval.layout_eval import FAKE_BANNER, main

    out = tmp_path / "layout.md"
    assert main(["--fake", "--dataset", "synthetic", "--out", str(out)]) == 0
    text = out.read_text(encoding="utf-8")
    assert FAKE_BANNER in text
    rows = [ln for ln in text.splitlines() if ln.startswith("| ") and "backend" not in ln]
    assert [r.split("|")[1].strip() for r in rows] == ["rules", "slm", "frontier"]
    assert "| rules | thresholds (code) | 0.90 |" in text      # deterministic: synthetic seed 2026


def test_distill_dataset_and_label_parser_need_no_torch():
    from slm_regime_classifier.distill_layout import build_examples, parse_label

    train, test = build_examples()
    assert (len(train), len(test)) == (300, 60)
    assert build_examples() == (train, test)                  # deterministic
    assert {e["label"] for e in train + test} <= set(LABELS)
    assert parse_label(" Table-heavy") == "table-heavy"
    assert parse_label("The page is mostly text.") == "text"
    assert parse_label("I cannot tell") == "invalid"
