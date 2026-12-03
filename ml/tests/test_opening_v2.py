"""F8-14: acilis agi boru hattinin birim testleri.

Kapsam: skor baglamlari, skor duyarli gnubg onsozu, korpus semasi, egitim veri
kumesi kurulumu, acilis kitabi, kapi yonlendirmesi, egitim dumani ve ONNX
disa aktarma. gnubg **cagrilmaz**; onsoz komutlari yalnizca metin olarak
dogrulanir.
"""

from __future__ import annotations

import json
from pathlib import Path

import numpy as np
import pytest

import gnubg_er
import opening_book as OB
import opening_corpus as OC
import opening_gate as OG
import opening_plan as OP
import opening_report as RP
import train_opening_v2 as TR
from tools import reference_gen as refgen

REPO_ROOT = Path(__file__).resolve().parents[2]


# ----------------------------------------------------------------------
# Skor baglamlari
# ----------------------------------------------------------------------


def test_score_contexts_cover_prompt_requirement():
    names = [c.name for c in OC.SCORE_CONTEXTS]
    assert names == [
        "money",
        "m5_0_0",
        "m5_2_2",
        "m5_4_4",
        "m5_crawford",
        "m5_postcrawford",
    ]
    assert OC.SCORE_CONTEXTS[0].is_money
    assert not OC.SCORE_CONTEXTS[1].is_money
    assert OC.CONTEXT_BY_NAME["m5_crawford"].is_crawford


def test_score_context_round_trip():
    for ctx in OC.SCORE_CONTEXTS:
        raw = ctx.to_dict()
        assert raw["name"] == ctx.name
        assert raw["matchLength"] == ctx.match_length
        assert raw["isCrawfordGame"] == ctx.is_crawford


# ----------------------------------------------------------------------
# Skor duyarli onsoz
# ----------------------------------------------------------------------


def _preamble(context_name: str) -> list[str]:
    referee = OC.ScoreAwareHintReferee(
        Path("X:/nonexistent/gnubg.exe"), OC.CONTEXT_BY_NAME[context_name], plies=2
    )
    return referee._preamble()


def test_money_preamble_uses_new_game():
    commands = _preamble("money")
    assert "new game" in commands
    assert not any(c.startswith("new match") for c in commands)
    assert not any(c.startswith("set score") for c in commands)


@pytest.mark.parametrize(
    "name,score",
    [("m5_0_0", "set score 0 0"), ("m5_2_2", "set score 2 2"), ("m5_4_4", "set score 4 4")],
)
def test_match_preamble_sets_score(name, score):
    commands = _preamble(name)
    assert "new match 5" in commands
    assert score in commands
    assert "set crawford" not in commands


def test_crawford_preamble_sets_crawford_after_score():
    commands = _preamble("m5_crawford")
    assert "new match 5" in commands
    assert "set crawford" in commands
    # ``set crawford`` skordan SONRA gelmeli
    assert commands.index("set crawford") > commands.index("set score 4 0")


def test_preamble_orders_new_match_before_cube_use_off():
    """``new match`` kup ayarlarini sifirlar; ``set cube use off`` sonra gelmeli."""
    for ctx in OC.SCORE_CONTEXTS:
        commands = _preamble(ctx.name)
        marker = "new game" if ctx.is_money else "new match %d" % ctx.match_length
        assert commands.index(marker) < commands.index("set cube use off")


def test_preamble_keeps_evaluation_settings_first():
    commands = _preamble("m5_2_2")
    assert commands[0] == "set evaluation chequerplay evaluation cubeful off"
    assert commands[1] == "set evaluation chequerplay evaluation plies 2"


# ----------------------------------------------------------------------
# Sentetik korpus
# ----------------------------------------------------------------------


def _synthetic_position(name, plan, ply, turn=1, dice=(3, 1), opening=True):
    board = list(refgen.START_BOARD)
    candidates = [
        {"board": list(board), "whiteOff": 0, "blackOff": 0},
        {"board": list(board), "whiteOff": 0, "blackOff": 0},
    ]
    labels = {}
    for ctx in OC.SCORE_CONTEXTS:
        labels[ctx.name] = {
            "equities": [0.10, 0.05],
            "moves": ["8/5 6/5", "13/10 6/5"],
            "bestIndex": 0,
            "bestMove": "8/5 6/5",
            "bestEquity": 0.10,
            "hintCount": 2,
            "mappingFailures": [],
        }
    return {
        "name": name,
        "gameId": 0,
        "ply": ply,
        "board": board,
        "turn": turn,
        "dice": list(dice),
        "whiteOff": 0,
        "blackOff": 0,
        "plan": plan,
        "opponentPlan": "anchoring",
        "pairIndex": 15,
        "opening": opening,
        "candidates": candidates,
        "labels": labels,
    }


def _synthetic_corpus():
    positions = []
    for i, plan in enumerate(OP.CONTACT_PLANS):
        positions.append(_synthetic_position("p%d" % i, plan, ply=i))
    positions.append(_synthetic_position("race", "purerace", ply=20, opening=False))
    return {
        "version": OC.CORPUS_VERSION,
        "openingPlies": OC.OPENING_PLIES,
        "labelPlies": 2,
        "seed": 1,
        "contexts": [c.to_dict() for c in OC.SCORE_CONTEXTS],
        "plans": list(OP.PLANS),
        "planCounts": {p: 1 for p in OP.PLANS},
        "positionCount": len(positions),
        "labelCount": len(positions) * len(OC.SCORE_CONTEXTS),
        "positions": positions,
    }


def test_check_corpus_accepts_valid_corpus():
    assert OC.check_corpus(_synthetic_corpus(), min_per_context=1, min_per_plan=1) == []


def test_check_corpus_flags_missing_context():
    corpus = _synthetic_corpus()
    for position in corpus["positions"]:
        position["labels"].pop("m5_4_4")
    problems = OC.check_corpus(corpus, min_per_context=1, min_per_plan=1)
    assert any("m5_4_4" in p for p in problems)


def test_check_corpus_flags_unknown_plan():
    corpus = _synthetic_corpus()
    corpus["positions"][0]["plan"] = "nonsense"
    problems = OC.check_corpus(corpus, min_per_context=1, min_per_plan=1)
    assert any("plan" in p.lower() for p in problems)


# ----------------------------------------------------------------------
# Egitim veri kumesi
# ----------------------------------------------------------------------


def test_build_dataset_shapes():
    dataset = TR.build_dataset(_synthetic_corpus())
    assert len(dataset) == 5 * len(OC.SCORE_CONTEXTS)
    assert dataset.x.shape[1] == gnubg_er.VECTOR_SIZE
    assert dataset.offsets.shape[0] == len(dataset) + 1
    assert dataset.offsets[-1] == dataset.x.shape[0]
    assert dataset.best.max() < 2
    assert dataset.plan.max() < TR.PLAN_COUNT
    assert dataset.meta["contexts"] == [c.name for c in OC.SCORE_CONTEXTS]


def test_build_dataset_is_score_sensitive():
    """Ayni tahta farkli skorda **farkli** vektor uretmeli."""
    dataset = TR.build_dataset(_synthetic_corpus())
    contexts = dataset.meta["contexts"]
    money = contexts.index("money")
    dmp = contexts.index("m5_4_4")
    rows = np.flatnonzero(dataset.context == money)
    rows_dmp = np.flatnonzero(dataset.context == dmp)
    assert rows.size and rows_dmp.size
    a = dataset.candidates(int(rows[0]))[0]
    b = dataset.candidates(int(rows_dmp[0]))[0]
    assert not np.array_equal(a, b)


def test_build_dataset_require_opening_filters_purerace():
    full = TR.build_dataset(_synthetic_corpus())
    opening = TR.build_dataset(_synthetic_corpus(), require_opening=True)
    assert len(opening) == len(full) - len(OC.SCORE_CONTEXTS)


def test_build_dataset_rejects_unknown_context():
    with pytest.raises(TR.OpeningTrainError):
        TR.build_dataset(_synthetic_corpus(), contexts=["nope"])


def test_build_dataset_skips_mapping_failures():
    corpus = _synthetic_corpus()
    corpus["positions"][0]["labels"]["money"]["mappingFailures"] = [
        {"move": "x", "reason": "y"}
    ]
    dataset = TR.build_dataset(corpus)
    assert len(dataset) == 5 * len(OC.SCORE_CONTEXTS) - 1


def test_dataset_subset_keeps_ragged_structure():
    dataset = TR.build_dataset(_synthetic_corpus())
    mask = np.zeros(len(dataset), dtype=bool)
    mask[::2] = True
    sub = dataset.subset(mask)
    assert len(sub) == int(mask.sum())
    assert sub.offsets[-1] == sub.x.shape[0]
    assert sub.offsets.shape[0] == len(sub) + 1


# ----------------------------------------------------------------------
# Acilis kitabi
# ----------------------------------------------------------------------


def test_build_book_only_takes_early_plies():
    book = OB.build_book(_synthetic_corpus())
    assert len(book) > 0
    assert all(entry.ply < OB.BOOK_PLIES for entry in book.entries)


def test_book_lookup_and_miss():
    book = OB.build_book(_synthetic_corpus())
    hit = book.lookup(refgen.START_BOARD, 1, [1, 3], "money")
    assert hit is not None
    assert hit.move == "8/5 6/5"
    assert book.lookup(refgen.START_BOARD, 1, [1, 3], "m5_4_4") is not None
    assert book.lookup(refgen.START_BOARD, 1, [6, 6], "money") is None


def test_book_dice_order_is_irrelevant():
    book = OB.build_book(_synthetic_corpus())
    assert book.lookup(refgen.START_BOARD, 1, [3, 1], "money") is not None
    assert book.lookup(refgen.START_BOARD, 1, [1, 3], "money") is not None


def test_book_round_trip(tmp_path):
    book = OB.build_book(_synthetic_corpus())
    path = book.save(tmp_path / "book.json")
    loaded = OB.OpeningBook.load(path)
    assert len(loaded) == len(book)
    assert loaded.lookup(refgen.START_BOARD, 1, [1, 3], "money").move == "8/5 6/5"


def test_book_rejects_unknown_version():
    with pytest.raises(OB.OpeningBookError):
        OB.OpeningBook.from_dict({"version": 99, "entries": []})


def test_book_coverage_reports_rate():
    corpus = _synthetic_corpus()
    book = OB.build_book(corpus)
    coverage = OB.book_coverage(book, corpus)
    assert coverage["eligible"] > 0
    assert 0.0 <= coverage["rate"] <= 1.0
    assert coverage["covered"] == coverage["eligible"]


def test_book_plan_distribution_covers_all_plans():
    distribution = OB.plan_distribution(OB.build_book(_synthetic_corpus()))
    assert set(distribution) == set(OP.PLANS)


# ----------------------------------------------------------------------
# Kapi
# ----------------------------------------------------------------------


def test_route_boundaries():
    assert OG.route(0) == "book"
    assert OG.route(OB.BOOK_PLIES - 1) == "book"
    assert OG.route(OB.BOOK_PLIES) == "net"
    assert OG.route(OG.OPENING_PLIES - 1) == "net"
    assert OG.route(OG.OPENING_PLIES) == "base"


def test_route_rejects_bad_configuration():
    with pytest.raises(OG.OpeningGateError):
        OG.route(-1)
    with pytest.raises(OG.OpeningGateError):
        OG.route(0, book_plies=5, opening_plies=5)


def test_gate_book_hit():
    gate = OG.OpeningGate(book=OB.build_book(_synthetic_corpus()))
    decision = gate.decide(refgen.START_BOARD, 1, [3, 1], "money", 0)
    assert decision.source == "book"
    assert decision.move == "8/5 6/5"
    assert decision.plan == "anchoring"


def test_gate_book_miss_falls_back_to_base():
    gate = OG.OpeningGate(book=OB.build_book(_synthetic_corpus()))
    decision = gate.decide(refgen.START_BOARD, 1, [6, 6], "money", 0)
    assert decision.source == "base"
    assert decision.move is None


def test_gate_without_book_falls_back_to_base():
    gate = OG.OpeningGate()
    assert gate.decide(refgen.START_BOARD, 1, [3, 1], "money", 0).source == "base"


class _FixedScorer:
    def __init__(self, logits):
        self._logits = list(logits)

    def logits(self, vectors):
        return list(self._logits)


def test_gate_net_picks_highest_logit():
    gate = OG.OpeningGate(scorer=_FixedScorer([0.1, 0.9, 0.3]))
    decision = gate.decide(
        refgen.START_BOARD,
        1,
        [3, 1],
        "money",
        OB.BOOK_PLIES,
        candidates=[[0.0]] * 3,
        moves=["a", "b", "c"],
        equities=[0.1, 0.2, 0.3],
    )
    assert decision.source == "net"
    assert decision.move == "b"
    assert decision.best_index == 1
    assert decision.equity == pytest.approx(0.2)


def test_gate_net_without_candidates_falls_back():
    gate = OG.OpeningGate(scorer=_FixedScorer([0.1]))
    decision = gate.decide(refgen.START_BOARD, 1, [3, 1], "money", OB.BOOK_PLIES)
    assert decision.source == "base"


def test_gate_net_rejects_logit_count_mismatch():
    gate = OG.OpeningGate(scorer=_FixedScorer([0.1, 0.2]))
    with pytest.raises(OG.OpeningGateError):
        gate.decide(
            refgen.START_BOARD, 1, [3, 1], "money", OB.BOOK_PLIES, candidates=[[0.0]] * 3
        )


def test_gate_base_beyond_opening():
    gate = OG.OpeningGate(book=OB.build_book(_synthetic_corpus()))
    assert gate.decide(refgen.START_BOARD, 1, [3, 1], "money", 40).source == "base"


def test_gate_histograms():
    gate = OG.OpeningGate(book=OB.build_book(_synthetic_corpus()))
    decisions = [
        gate.decide(refgen.START_BOARD, 1, [3, 1], "money", 0),
        gate.decide(refgen.START_BOARD, 1, [3, 1], "money", 40),
    ]
    assert OG.source_histogram(decisions) == {"book": 1, "net": 0, "base": 1}
    assert OG.plan_histogram(decisions)["anchoring"] == 2


def test_gate_to_dict():
    gate = OG.OpeningGate(book=OB.build_book(_synthetic_corpus()))
    raw = gate.to_dict()
    assert raw["bookPlies"] == OB.BOOK_PLIES
    assert raw["openingPlies"] == OG.OPENING_PLIES
    assert raw["hasBook"] is True


# ----------------------------------------------------------------------
# Egitim dumani
# ----------------------------------------------------------------------


def test_train_opening_smoke():
    torch = pytest.importorskip("torch")
    dataset = TR.build_dataset(_synthetic_corpus())
    run = TR.train_opening(
        dataset,
        profile="small",
        seed=0,
        steps=6,
        batch=4,
        eval_every=3,
        val_fraction=0.25,
        device="cpu",
    )
    assert run["seed"] == 0
    assert run["params"] > 0
    assert run["trainSize"] + run["valSize"] == len(dataset)
    assert np.isfinite(run["bestValLoss"])
    assert 0.0 <= run["val"]["top1"] <= 1.0
    assert 0.0 <= run["val"]["planAcc"] <= 1.0
    assert isinstance(run["model"], torch.nn.Module)


def test_train_opening_rejects_empty_dataset():
    dataset = TR.build_dataset(_synthetic_corpus())
    empty = dataset.subset(np.zeros(len(dataset), dtype=bool))
    with pytest.raises(TR.OpeningTrainError):
        TR.train_opening(empty, profile="small", steps=1)


def test_export_opening_onnx(tmp_path):
    pytest.importorskip("torch")
    pytest.importorskip("onnx")
    dataset = TR.build_dataset(_synthetic_corpus())
    run = TR.train_opening(
        dataset, profile="small", seed=0, steps=3, batch=4, eval_every=0, val_fraction=0.0
    )
    path = TR.export_opening_onnx(run["model"], tmp_path / "opening.onnx")
    assert path.exists() and path.stat().st_size > 0


def test_equity_weights_match_equity_module():
    import equity

    torch = pytest.importorskip("torch")
    weights = TR._equity_weights(torch.zeros(1, 6))
    assert np.allclose(weights.numpy(), np.asarray(equity.EQUITY_WEIGHTS, dtype=np.float32))


# ----------------------------------------------------------------------
# Olcum raporu
# ----------------------------------------------------------------------


class _IndexScorer:
    """Her zaman 0. adayi secer (en iyi hamle sentetik korpusta 0'dir)."""

    def logits(self, vectors):
        return [1.0] + [0.0] * (len(vectors) - 1)


class _LastScorer:
    """Her zaman son adayi secer (kayip > 0 olmali)."""

    def logits(self, vectors):
        return [0.0] * (len(vectors) - 1) + [1.0]


def test_report_dataset_equities_align_with_dataset():
    corpus = _synthetic_corpus()
    contexts = [c["name"] for c in corpus["contexts"]]
    dataset = TR.build_dataset(corpus)
    equities = RP._dataset_equities(corpus, contexts)
    assert len(equities) == len(dataset)
    for i, row in enumerate(equities):
        assert len(row) == dataset.candidates(i).shape[0]


def test_report_perfect_scorer_has_zero_er():
    corpus = _synthetic_corpus()
    report = RP.build_report(corpus, models={"perfect": _IndexScorer()})
    summary = report["models"]["perfect"]
    assert summary["er"] == pytest.approx(0.0)
    assert summary["top1"] == pytest.approx(1.0)
    assert summary["coverage"] == pytest.approx(1.0)


def test_report_worst_scorer_has_positive_er():
    corpus = _synthetic_corpus()
    report = RP.build_report(corpus, models={"worst": _LastScorer()})
    summary = report["models"]["worst"]
    assert summary["er"] > 0.0
    assert summary["top1"] == pytest.approx(0.0)


def test_report_breakdowns_cover_all_contexts_and_plans():
    corpus = _synthetic_corpus()
    report = RP.build_report(corpus, models={"m": _IndexScorer()})
    summary = report["models"]["m"]
    assert set(summary["byContext"]) == {c["name"] for c in corpus["contexts"]}
    assert set(summary["byPlan"]) == set(OP.PLANS)
    assert set(summary["byPly"]) == {"0", "1", "2", "3", "20"}


def test_report_markdown_renders():
    corpus = _synthetic_corpus()
    report = RP.build_report(
        corpus, models={"m": _IndexScorer()}, book=OB.build_book(corpus)
    )
    text = RP.render_markdown(report)
    assert "# F8-14" in text
    assert "Skor baglamina gore" in text
    assert "Plana gore" in text
    assert "Acilis kitabi" in text


def test_report_rejects_equity_length_mismatch():
    corpus = _synthetic_corpus()
    dataset = TR.build_dataset(corpus)
    with pytest.raises(RP.OpeningReportError):
        RP.evaluate(dataset, np.zeros(len(dataset), dtype=np.int64), [[0.0]])


def test_report_masks_unlabelled_picks():
    """Etiketsiz aday secilirse kayip **maskelenir**, negatif sayilmaz."""
    corpus = _synthetic_corpus()
    dataset = TR.build_dataset(corpus)
    equities = [[0.10, None] for _ in range(len(dataset))]
    result = RP.evaluate(dataset, np.ones(len(dataset), dtype=np.int64), equities)
    assert not result["valid"].any()
    assert np.all(np.isnan(result["loss"]))


def test_report_holdout_matches_training_split():
    """Raporun held-out bolmesi ``train_opening``in bolmesiyle **birebir** ayni."""
    corpus = _synthetic_corpus()
    dataset = TR.build_dataset(corpus)
    holdout = RP.holdout_indices(dataset, seed=3, val_fraction=0.2)
    rng = np.random.default_rng(3)
    order = rng.permutation(len(dataset))
    n_val = int(round(len(dataset) * 0.2))
    assert np.array_equal(holdout, np.sort(order[:n_val]))


def test_report_holdout_is_disjoint_from_training():
    corpus = _synthetic_corpus()
    dataset = TR.build_dataset(corpus)
    holdout = RP.holdout_indices(dataset, seed=0, val_fraction=0.2)
    train = np.setdiff1d(np.arange(len(dataset)), holdout)
    assert holdout.size and train.size
    assert not set(holdout.tolist()) & set(train.tolist())


def test_report_holdout_summary_present():
    corpus = _synthetic_corpus()
    report = RP.build_report(
        corpus, models={"m": _IndexScorer()}, holdout_seed=0, val_fraction=0.2
    )
    hold = report["models"]["m"]["holdout"]
    assert hold["positions"] < report["models"]["m"]["positions"]
    assert hold["er"] == pytest.approx(0.0)


def test_onnx_export_matches_torch_logits():
    """Disa aktarim **politika logit'lerini** korur (bayat ONNX regresyonu)."""
    torch = pytest.importorskip("torch")
    corpus = _synthetic_corpus()
    dataset = TR.build_dataset(corpus)
    run = TR.train_opening(dataset, profile="small", seed=0, steps=2, batch=8)
    model, plan_head = run["model"], run["planHead"]
    block = dataset.candidates(0)
    with torch.no_grad():
        _probs, logit = model(torch.from_numpy(block))
    expected = logit.squeeze(-1).numpy()

    out = TR.export_opening_onnx(model, Path("_opening_export_test.onnx"), plan_head=plan_head)
    try:
        import onnxruntime as ort

        session = ort.InferenceSession(str(out), providers=["CPUExecutionProvider"])
        names = [o.name for o in session.get_outputs()]
        assert names == ["probs", "policy_logit", "plan_logits"]
        got = session.run(["policy_logit"], {"features": block})[0].reshape(-1)
        assert np.allclose(got, expected, atol=1e-4)
    finally:
        out.unlink(missing_ok=True)


# ----------------------------------------------------------------------
# Gercek korpus (varsa)
# ----------------------------------------------------------------------


CORPUS_PATH = REPO_ROOT / "ml" / "artifacts" / "opening_corpus_v2.json"


@pytest.mark.skipif(not CORPUS_PATH.exists(), reason="acilis korpusu uretilmedi")
def test_real_corpus_satisfies_prompt_constraints():
    corpus = json.loads(CORPUS_PATH.read_text(encoding="utf-8"))
    assert OC.check_corpus(corpus) == []
    assert corpus["positionCount"] >= 100
    for plan in OP.CONTACT_PLANS:
        assert corpus["planCounts"][plan] >= OC.MIN_PER_PLAN
