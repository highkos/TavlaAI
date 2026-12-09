"""Etiket antisimetrisi olcumu (``ml/label_antisymmetry.py``)."""

from __future__ import annotations

import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ML = HERE.parent
if str(ML) not in sys.path:
    sys.path.insert(0, str(ML))

import label_antisymmetry as L  # noqa: E402


class FakeSession:
    """``eval_afterstates`` cagrilarini ``turn`` anahtarli listelere baglar.

    ``measure_case`` equity'yi ``-_equity_at(...)`` ile okur, bu yuzden
    tabloya **negatif** yazilir; boylece testte verilen sayilar dogrudan
    ``eqPos``/``eqFlip`` olur.
    """

    def __init__(self, by_turn):
        self.by_turn = {int(k): list(v) for k, v in by_turn.items()}
        self.calls = []

    def eval_afterstates(self, boards, turn, *, dists=False):
        self.calls.append(int(turn))
        values = self.by_turn[int(turn)]
        assert len(values) == len(boards)
        return [{"2": -float(v)} for v in values]


def _case(name="c1", phase="contact", turn=1, count=2):
    return {
        "name": name,
        "phase": phase,
        "turn": turn,
        "afterStates": [
            {"board": [0] * 26, "whiteOff": 0, "blackOff": 0} for _ in range(count)
        ],
    }


def test_453_measure_case_decomposes_even_and_odd() -> None:
    """``even``/``odd`` ayrisimi ve turetilen buyuklukler dogru."""
    session = FakeSession({-1: [0.0, 0.4], 1: [0.0, -0.2]})
    row = L.measure_case(session, _case(), 2)

    assert row["eqPos"] == [0.0, 0.4]
    assert row["eqFlip"] == [0.0, -0.2]
    assert row["vPos"] == pytest.approx(0.4)
    assert row["vFlip"] == pytest.approx(0.0)
    assert row["gap"] == pytest.approx(0.4)
    assert row["sameMoveGap"] == pytest.approx(0.2)
    assert row["floorMse"] == pytest.approx(0.04)
    assert row["evenSpread"] == pytest.approx(0.1)
    assert row["oddSpread"] == pytest.approx(0.3)
    assert row["bestIndexAgrees"] is False


def test_454_odd_er_is_zero_when_odd_ranks_like_the_target() -> None:
    """``odd`` ayni afterstate'i sectiginde ER tabani 0'dir."""
    session = FakeSession({-1: [0.0, 0.4], 1: [0.0, -0.2]})
    row = L.measure_case(session, _case(), 2)
    assert row["oddEr"] == pytest.approx(0.0)
    assert row["evenEr"] == pytest.approx(0.0)


def test_455_odd_er_positive_when_even_component_flips_the_ranking() -> None:
    """Cift bilesen siralamayi bozarsa antisimetrik modelin tabani pozitiftir."""
    session = FakeSession({-1: [0.5, 0.4], 1: [0.1, -0.6]})
    row = L.measure_case(session, _case(), 2)

    # even = [0.3, -0.1], odd = [0.2, 0.5]
    assert row["vPos"] == pytest.approx(0.5)
    assert row["vFlip"] == pytest.approx(0.1)
    assert row["gap"] == pytest.approx(0.6)
    assert row["oddEr"] == pytest.approx(0.1)
    assert row["evenEr"] == pytest.approx(0.0)
    assert row["evenSpread"] == pytest.approx(0.4)
    assert row["oddSpread"] == pytest.approx(0.3)
    assert row["floorMse"] == pytest.approx(0.09)


def test_456_measure_reuses_cached_pos_equities() -> None:
    """``pos_equities`` verilirse yalnizca karsi bakis hesaplanir."""
    session = FakeSession({-1: [9.0, 9.0], 1: [0.0, -0.2]})
    row = L.measure_case(session, _case(), 2, eq_pos=[0.0, 0.4])
    assert row["eqPos"] == [0.0, 0.4]
    assert session.calls == [1]


def test_457_measure_loops_over_cases() -> None:
    """``measure`` her vaka icin bir satir uretir."""
    session = FakeSession({-1: [0.0, 0.4], 1: [0.0, -0.2]})
    rows = L.measure(session, [_case("a"), _case("b")], 2, progress=False)
    assert [r["name"] for r in rows] == ["a", "b"]


def test_458_summarize_aggregates_and_reports_floor_share() -> None:
    """``summarize`` ortalama ve taban payini dogru hesaplar."""
    rows = [
        {"name": "a", "phase": "contact", "gap": 0.4, "sameMoveGap": 0.2,
         "vPos": 0.4, "floorMse": 0.04, "oddEr": 0.0, "evenEr": 0.0,
         "evenSpread": 0.1, "oddSpread": 0.3, "bestIndexAgrees": False},
        {"name": "b", "phase": "race", "gap": -0.2, "sameMoveGap": -0.2,
         "vPos": 0.2, "floorMse": 0.01, "oddEr": 0.1, "evenEr": 0.0,
         "evenSpread": 0.3, "oddSpread": 0.1, "bestIndexAgrees": True},
    ]
    report = L.summarize(rows)

    assert report["caseCount"] == 2
    assert report["gap"]["max"] == pytest.approx(0.4)
    assert report["gap"]["mean"] == pytest.approx(0.3)
    assert report["floorMse"] == pytest.approx(0.025)
    assert report["valueMse"] == pytest.approx(0.1)
    assert report["floorShare"] == pytest.approx(0.25)
    assert report["oddEr"] == pytest.approx(0.05)
    assert report["evenSpread"] == pytest.approx(0.2)
    assert report["oddSpread"] == pytest.approx(0.2)
    assert report["evenShare"] == pytest.approx(1.0)
    assert report["exactRate"] == pytest.approx(0.0)
    assert report["bestIndexAgreement"] == pytest.approx(0.5)
    assert set(report["byPhase"]) == {"contact", "race"}
    assert report["byPhase"]["race"]["oddEr"] == pytest.approx(0.1)


def test_459_summarize_handles_empty_input() -> None:
    """Bos girdi cokme yerine sifir vaka dondurur."""
    assert L.summarize([]) == {"caseCount": 0}
    assert "vaka yok" in L.build_markdown({"caseCount": 0})


def test_460_build_markdown_carries_the_er_ceiling() -> None:
    """Markdown raporu ER tabanini ve faz tablosunu tasir."""
    rows = [
        {"name": "a", "phase": "contact", "gap": 0.4, "sameMoveGap": 0.2,
         "vPos": 0.4, "floorMse": 0.04, "oddEr": 0.02, "evenEr": 0.0,
         "evenSpread": 0.1, "oddSpread": 0.3, "bestIndexAgrees": False},
    ]
    text = L.build_markdown(L.summarize(rows))
    assert "oddEr" in text
    assert "evenShare" in text
    assert "| contact | 1 |" in text
    assert "0.020000" in text


def test_461_stats_and_percentile_are_sane() -> None:
    """``_stats``/``_percentile`` bilinen degerlerde dogru."""
    assert L._percentile([], 0.5) == 0.0
    assert L._percentile([0.3], 0.9) == pytest.approx(0.3)
    assert L._percentile([0.0, 1.0], 0.5) == pytest.approx(0.5)
    stats = L._stats([0.0, 0.3, 0.4])
    assert stats["count"] == 3
    assert stats["max"] == pytest.approx(0.4)
    assert stats["mean"] == pytest.approx(0.7 / 3)
    assert stats["rms"] == pytest.approx((0.25 / 3) ** 0.5)
    assert L._stats([])["count"] == 0


def test_462_cli_contract() -> None:
    """CLI sozlesmesi: korpus zorunlu, isci ve onbellek secenekleri var."""
    ap = L.build_parser()
    args = ap.parse_args(["--corpus", "c.json"])
    assert args.split == "test"
    assert args.plies == L.DEFAULT_PLIES
    assert args.workers == 1
    assert args.pos_cache is None
    assert args.cache is None
    with pytest.raises(SystemExit):
        ap.parse_args([])
