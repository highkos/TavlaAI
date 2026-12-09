"""Deger kafasi bakis acisi teshisi (``ml/value_diag.py``)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

import pytest

HERE = Path(__file__).resolve().parent
ML = HERE.parent
if str(ML) not in sys.path:
    sys.path.insert(0, str(ML))

import er_paths  # noqa: E402
import gnubg_er  # noqa: E402
import value_diag  # noqa: E402


class FakeScorer:
    """``values``/``logits`` cagrilarini sabit listelere baglar."""

    def __init__(self, turn_values, opp_values, logits=None):
        self.turn_values = list(turn_values)
        self.opp_values = list(opp_values)
        self.logits_by_index = list(logits) if logits is not None else None
        self.value_calls = 0

    def values(self, vectors):
        self.value_calls += 1
        out = []
        for (perspective, index) in vectors:
            out.append(
                self.turn_values[index] if perspective > 0 else self.opp_values[index]
            )
        return out

    def logits(self, vectors):
        return [self.logits_by_index[index] for (_, index) in vectors]


def _case(phase="contact", turn=1, count=2):
    return {
        "name": "c-%s" % phase,
        "phase": phase,
        "turn": turn,
        "afterStates": [
            {"board": "b%d" % i, "whiteOff": 0, "blackOff": 0} for i in range(count)
        ],
    }


def test_argmax_picks_maximum() -> None:
    assert value_diag.argmax([0.1, 0.9, 0.4]) == 1


def test_argmax_first_wins_tie() -> None:
    assert value_diag.argmax([0.5, 0.5, 0.1]) == 0


def test_argmax_empty_raises() -> None:
    with pytest.raises(ValueError):
        value_diag.argmax([])


def test_symmetric_values_halves_difference() -> None:
    assert value_diag.symmetric_values([1.0, 0.0], [2.0, 0.0]) == [-0.5, 0.0]


def test_symmetric_values_length_mismatch_raises() -> None:
    with pytest.raises(ValueError):
        value_diag.symmetric_values([1.0], [1.0, 2.0])


def test_choose_value_uses_turn_perspective() -> None:
    assert value_diag.choose_value([1.0, 0.0], [2.0, 0.0], "contact") == 0


def test_choose_oppvalue_uses_opponent_perspective() -> None:
    assert value_diag.choose_oppvalue([1.0, 0.0], [2.0, 0.0], "contact") == 1


def test_choose_symvalue_uses_symmetric_values() -> None:
    assert value_diag.choose_symvalue([1.0, 0.0], [2.0, 0.0], "contact") == 1


def test_choose_racefix_uses_symmetric_in_race() -> None:
    assert value_diag.choose_racefix([1.0, 0.0], [2.0, 0.0], "race") == 1


def test_choose_racefix_uses_value_in_contact() -> None:
    assert value_diag.choose_racefix([1.0, 0.0], [2.0, 0.0], "contact") == 0


def test_antisymmetry_gap_zero_for_antisymmetric() -> None:
    assert value_diag.antisymmetry_gap([1.0, 2.0], [-1.0, -2.0]) == 0.0


def test_antisymmetry_gap_detects_asymmetry() -> None:
    assert value_diag.antisymmetry_gap([1.0, 2.0], [0.0, 1.0]) == 3.0


def test_antisymmetry_gap_empty_is_zero() -> None:
    assert value_diag.antisymmetry_gap([], []) == 0.0


def test_argmax_agreement_true_when_consistent() -> None:
    assert value_diag.argmax_agreement([1.0, 2.0], [-1.0, -2.0]) is True


def test_argmax_agreement_false_when_conflicting() -> None:
    assert value_diag.argmax_agreement([1.0, 0.0], [2.0, 0.0]) is False


def test_symmetry_summary_empty() -> None:
    summary = value_diag.symmetry_summary([])
    assert summary["caseCount"] == 0
    assert summary["argmaxAgreement"] == 0.0


def test_symmetry_summary_aggregates() -> None:
    summary = value_diag.symmetry_summary(
        [([1.0, 2.0], [-1.0, -2.0]), ([1.0, 0.0], [2.0, 0.0])]
    )
    assert summary["caseCount"] == 2
    assert summary["maxAbsSum"] == 3.0
    assert summary["meanAbsSum"] == 1.5
    assert summary["argmaxAgreement"] == 0.5


def test_chooser_names_cover_all_value_choosers() -> None:
    assert set(value_diag.CHOOSER_NAMES) == {"policy"} | set(
        value_diag.VALUE_CHOOSERS
    )


def test_afterstate_values_returns_both_perspectives(monkeypatch) -> None:
    monkeypatch.setattr(
        er_paths,
        "_vectors_for",
        lambda states, perspective: [(perspective, i) for i in range(len(states))],
    )
    scorer = FakeScorer([1.0, 0.0], [2.0, 0.0])
    v_turn, v_opp = value_diag.afterstate_values(scorer, _case(turn=1))
    assert v_turn == [1.0, 0.0]
    assert v_opp == [2.0, 0.0]


def _diagnose_fixture(monkeypatch, names=None):
    monkeypatch.setattr(
        value_diag,
        "afterstate_values",
        lambda scorer, case: ([1.0, 0.0], [2.0, 0.0]),
    )
    monkeypatch.setattr(er_paths, "choose_policy", lambda scorer, case: 0)
    cases = [_case("contact"), _case("race"), _case("bar")]
    equities = [[0.0, -0.5]] * 3
    best = [0, 0, 0]
    kwargs = {"names": names} if names is not None else {}
    return value_diag.diagnose(FakeScorer([], []), cases, equities, best, **kwargs)


def test_diagnose_reports_every_chooser(monkeypatch) -> None:
    report = _diagnose_fixture(monkeypatch)
    assert set(report["paths"]) == set(value_diag.CHOOSER_NAMES)
    assert report["caseCount"] == 3


def test_diagnose_exact_match_rate(monkeypatch) -> None:
    report = _diagnose_fixture(monkeypatch)
    paths = report["paths"]
    assert paths["policy"]["exactMatchRate"] == 1.0
    assert paths["value"]["exactMatchRate"] == 1.0
    assert paths["oppvalue"]["exactMatchRate"] == 0.0
    assert paths["racefix"]["exactMatchRate"] == pytest.approx(2.0 / 3.0, abs=1e-6)


def test_diagnose_losses_match_equity_gap(monkeypatch) -> None:
    report = _diagnose_fixture(monkeypatch)
    paths = report["paths"]
    assert paths["policy"]["mean"] == 0.0
    assert paths["value"]["mean"] == 0.0
    assert paths["oppvalue"]["mean"] == pytest.approx(0.5, abs=1e-6)
    assert paths["racefix"]["mean"] == pytest.approx(1.0 / 6.0, abs=1e-6)


def test_diagnose_rejects_unknown_chooser(monkeypatch) -> None:
    with pytest.raises(ValueError):
        _diagnose_fixture(monkeypatch, names=["policy", "nope"])


def test_diagnose_rejects_length_mismatch() -> None:
    with pytest.raises(ValueError):
        value_diag.diagnose(FakeScorer([], []), [_case()], [[0.0, 0.0]], [0, 0])


def test_measure_reference_negates_equity(monkeypatch) -> None:
    monkeypatch.setattr(gnubg_er, "_equity_at", lambda table, plies: table)

    class FakeSession:
        def __init__(self):
            self.calls = []

        def eval_afterstates(self, boards, perspective):
            self.calls.append((list(boards), perspective))
            return [{"b0": 0.2, "b1": -0.3}[b] for b in boards]

    session = FakeSession()
    equities, best = value_diag.measure_reference(
        session, [_case(turn=1)], plies=2, progress=False
    )
    assert equities == [[-0.2, 0.3]]
    assert best == [1]
    assert session.calls[0][1] == -1


def test_load_reference_missing_returns_none(tmp_path) -> None:
    assert value_diag.load_reference(tmp_path / "nope.json", [_case()]) is None


def test_load_reference_case_count_mismatch(tmp_path) -> None:
    path = tmp_path / "ref.json"
    path.write_text(
        json.dumps({"caseCount": 2, "equities": [[0.0]], "best": [0]}),
        encoding="utf-8",
    )
    assert value_diag.load_reference(path, [_case()]) is None


def test_case_digest_is_stable_and_name_sensitive() -> None:
    a = [_case("contact"), _case("race")]
    assert value_diag.case_digest(a) == value_diag.case_digest(list(a))
    b = [_case("contact"), _case("bar")]
    assert value_diag.case_digest(a) != value_diag.case_digest(b)


def test_load_reference_rejects_same_count_different_cases(tmp_path) -> None:
    path = tmp_path / "ref.json"
    value_diag.save_reference(path, [_case("contact")], [[0.1, -0.2]], [0])
    assert value_diag.load_reference(path, [_case("race")]) is None


def test_save_and_load_reference_roundtrip(tmp_path) -> None:
    path = tmp_path / "sub" / "ref.json"
    cases = [_case("contact")]
    value_diag.save_reference(path, cases, [[0.1, -0.2]], [0])
    equities, best = value_diag.load_reference(path, cases)
    assert equities == [[0.1, -0.2]]
    assert best == [0]


def test_build_markdown_contains_rows(monkeypatch) -> None:
    report = _diagnose_fixture(monkeypatch)
    report["model"] = "m.onnx"
    report["plies"] = 2
    text = value_diag.build_markdown(report)
    assert "| `policy` |" in text
    assert "| `racefix` |" in text
    assert "Antisimetri" in text


def test_filter_phase_none_returns_all() -> None:
    cases = [_case("contact"), _case("race")]
    assert value_diag.filter_phase(cases, None) == cases


def test_filter_phase_all_returns_all() -> None:
    cases = [_case("contact"), _case("race")]
    assert value_diag.filter_phase(cases, "all") == cases


def test_filter_phase_selects_one_phase() -> None:
    cases = [_case("contact"), _case("race"), _case("race")]
    kept = value_diag.filter_phase(cases, "race")
    assert len(kept) == 2
    assert all(c["phase"] == "race" for c in kept)


def test_filter_phase_unknown_phase_is_empty() -> None:
    assert value_diag.filter_phase([_case("contact")], "bearoff") == []


def test_build_parser_defaults() -> None:
    args = value_diag.build_parser().parse_args(
        ["--model", "m.onnx", "--corpus", "c.json"]
    )
    assert args.split == "test"
    assert args.plies == value_diag.DEFAULT_PLIES
    assert args.paths == ",".join(value_diag.CHOOSER_NAMES)
    assert args.phase is None

def test_symmetry_summary_by_phase_splits_cases() -> None:
    pairs = [([1.0, 0.0], [-1.0, 0.0]), ([1.0, 0.0], [0.0, 0.0])]
    summary = value_diag.symmetry_summary(pairs, ["race", "contact"])
    assert summary["caseCount"] == 2
    assert summary["byPhase"]["race"]["caseCount"] == 1
    assert summary["byPhase"]["race"]["maxAbsSum"] == 0.0
    assert summary["byPhase"]["contact"]["maxAbsSum"] == 1.0


def test_symmetry_summary_by_phase_groups_repeats() -> None:
    pairs = [([1.0], [-1.0]), ([1.0], [-1.0]), ([1.0], [0.0])]
    summary = value_diag.symmetry_summary(pairs, ["race", "race", "bar"])
    assert summary["byPhase"]["race"]["caseCount"] == 2
    assert summary["byPhase"]["race"]["argmaxAgreement"] == 1.0
    assert summary["byPhase"]["bar"]["argmaxAgreement"] == 1.0


def test_symmetry_summary_without_phases_has_empty_by_phase() -> None:
    summary = value_diag.symmetry_summary([([1.0], [-1.0])])
    assert summary["byPhase"] == {}


def test_symmetry_summary_empty_pairs_has_empty_by_phase() -> None:
    summary = value_diag.symmetry_summary([], ["race"])
    assert summary["caseCount"] == 0
    assert summary["byPhase"] == {}


def test_symmetry_summary_phase_length_mismatch_raises() -> None:
    try:
        value_diag.symmetry_summary([([1.0], [-1.0])], ["race", "bar"])
    except ValueError as exc:
        assert "faz uzunlugu" in str(exc)
    else:
        raise AssertionError("ValueError bekleniyordu")


def test_build_markdown_renders_phase_symmetry_table() -> None:
    report = {
        "model": "m.onnx",
        "caseCount": 1,
        "split": "test",
        "plies": 2,
        "paths": {},
        "symmetry": {
            "caseCount": 1,
            "maxAbsSum": 0.5,
            "meanAbsSum": 0.5,
            "argmaxAgreement": 1.0,
            "byPhase": {
                "race": {
                    "caseCount": 1,
                    "maxAbsSum": 0.5,
                    "meanAbsSum": 0.5,
                    "argmaxAgreement": 1.0,
                }
            },
        },
    }
    text = value_diag.build_markdown(report)
    assert "| faz | vaka |" in text
    assert "| `race` | 1 | 0.500000 | 0.500000 | 1.000 |" in text


def test_diagnose_records_phase_symmetry(monkeypatch) -> None:
    report = _diagnose_fixture(monkeypatch)
    by_phase = report["symmetry"]["byPhase"]
    assert set(by_phase) == {"bar", "contact", "race"}
    assert all(b["caseCount"] == 1 for b in by_phase.values())

def test_blend_values_alpha_one_is_v_turn() -> None:
    assert value_diag.blend_values([1.0, 2.0], [3.0, 4.0], 1.0) == [1.0, 2.0]


def test_blend_values_alpha_half_is_symmetric() -> None:
    blended = value_diag.blend_values([1.0, 2.0], [3.0, 4.0], 0.5)
    assert blended == [-1.0, -1.0]


def test_blend_values_alpha_zero_is_negated_opponent() -> None:
    assert value_diag.blend_values([1.0], [3.0], 0.0) == [-3.0]


def test_blend_values_rejects_bad_alpha() -> None:
    try:
        value_diag.blend_values([1.0], [2.0], 1.5)
    except ValueError as exc:
        assert "alfa" in str(exc)
    else:
        raise AssertionError("ValueError bekleniyordu")


def test_blend_values_rejects_length_mismatch() -> None:
    try:
        value_diag.blend_values([1.0], [2.0, 3.0], 0.5)
    except ValueError as exc:
        assert "uzunluk" in str(exc)
    else:
        raise AssertionError("ValueError bekleniyordu")


def test_alpha_sweep_reports_every_phase_and_alpha(monkeypatch) -> None:
    monkeypatch.setattr(
        value_diag,
        "afterstate_values",
        lambda scorer, case: ([1.0, 0.0], [2.0, 0.0]),
    )
    cases = [_case("contact"), _case("race")]
    equities = [[0.0, -0.5], [0.0, -0.5]]
    sweep = value_diag.alpha_sweep(
        FakeScorer([], []), cases, equities, [0, 0], alphas=(1.0, 0.5)
    )
    assert set(sweep) == {"contact", "race"}
    assert set(sweep["race"]) == {1.0, 0.5}
    assert sweep["race"][1.0] == 0.0


def test_alpha_sweep_rejects_length_mismatch() -> None:
    try:
        value_diag.alpha_sweep(FakeScorer([], []), [_case("race")], [], [0])
    except ValueError as exc:
        assert "uyusmuyor" in str(exc)
    else:
        raise AssertionError("ValueError bekleniyordu")


def test_build_alpha_markdown_has_header_and_rows() -> None:
    text = value_diag.build_alpha_markdown(
        {"race": {1.0: 0.5, 0.5: 0.25}}, alphas=(1.0, 0.5)
    )
    assert "| faz | 1.0 | 0.5 |" in text
    assert "| `race` | 0.500000 | 0.250000 |" in text


def test_build_parser_alpha_sweep_defaults_off() -> None:
    args = value_diag.build_parser().parse_args(
        ["--model", "m.onnx", "--corpus", "c.json"]
    )
    assert args.alpha_sweep is False
