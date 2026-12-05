"""F8-16: yaris korpusu recete olcumunun testleri."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import gnubg_er
import race_recipe


def _corpus(tmp_path: Path, *, phases=("contact", "bar", "race"), per=4) -> Path:
    cases = []
    splits = {"test": []}
    for phase in phases:
        for i in range(per):
            name = "%s-%02d" % (phase, i)
            cases.append({"name": name, "phase": phase, "board": [0] * 26, "turn": 1})
            splits["test"].append(name)
    path = tmp_path / "corpus.json"
    path.write_text(json.dumps({"cases": cases, "splits": splits}), encoding="utf-8")
    return path


def _er(tmp_path: Path, run: str, seed: str, losses: dict[str, float], *, plies=2) -> Path:
    directory = tmp_path / run / seed
    directory.mkdir(parents=True, exist_ok=True)
    payload = {
        "model": "%s.onnx" % (run,),
        "plies": plies,
        "positions": len(losses),
        "skipped": [],
        "overall": {"count": len(losses), "er": sum(losses.values()) / len(losses), "se": None},
        "byPhase": {},
        "caseLosses": losses,
    }
    path = directory / "er.json"
    path.write_text(json.dumps(payload), encoding="utf-8")
    return path


def _losses(contact=0.004, bar=0.004, race=0.004, per=4) -> dict[str, float]:
    out: dict[str, float] = {}
    for phase, value in (("contact", contact), ("bar", bar), ("race", race)):
        for i in range(per):
            out["%s-%02d" % (phase, i)] = value
    return out


def test_load_corpus_rejects_missing_cases(tmp_path):
    path = tmp_path / "c.json"
    path.write_text(json.dumps({"splits": {"test": []}}), encoding="utf-8")
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.load_corpus(path)


def test_select_cases_keeps_corpus_order(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    picked = race_recipe.select_cases(corpus, "test")
    assert [c["name"] for c in picked] == [c["name"] for c in corpus["cases"]]


def test_select_cases_all_returns_everything(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    assert len(race_recipe.select_cases(corpus, "all")) == len(corpus["cases"])


def test_select_cases_rejects_unknown_split(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.select_cases(corpus, "val")


def test_select_cases_rejects_missing_case(tmp_path):
    path = _corpus(tmp_path)
    data = json.loads(path.read_text(encoding="utf-8"))
    data["splits"]["test"].append("yok-99")
    path.write_text(json.dumps(data), encoding="utf-8")
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.select_cases(race_recipe.load_corpus(path), "test")


def test_summary_reports_mean_and_se():
    out = race_recipe._summary([0.002, 0.004])
    assert out["count"] == 2
    assert out["er"] == pytest.approx(0.003)
    assert out["se"] == pytest.approx(0.001)


def test_summary_handles_empty():
    assert race_recipe._summary([]) == {"count": 0, "er": None, "se": None}


def test_measure_model_rejects_missing_file(tmp_path):
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.measure_model(
            tmp_path / "yok.onnx", [], gnubg=tmp_path / "gnubg.exe", progress=False
        )


class _FakeResult:
    def __init__(self, name, loss):
        self.name = name
        self.equity_loss = loss


def _capture_measure(monkeypatch, results):
    seen = {}

    def fake_measure(model, cases, **kwargs):
        seen["model"] = model
        seen["cases"] = list(cases)
        seen.update(kwargs)
        return list(results), []

    monkeypatch.setattr(race_recipe.gnubg_er, "measure", fake_measure)
    return seen


def test_measure_model_defaults_to_persistent_without_hint(tmp_path, monkeypatch):
    model = tmp_path / "m.onnx"
    model.write_bytes(b"x")
    seen = _capture_measure(monkeypatch, [_FakeResult("a", 0.002)])
    out = race_recipe.measure_model(
        model, [{"name": "a", "phase": "race"}], gnubg=tmp_path / "g.exe", progress=False
    )
    assert seen["persistent"] is True
    assert seen["hint"] is False
    assert out["positions"] == 1
    assert out["overall"]["er"] == pytest.approx(0.002)


def test_measure_model_can_disable_persistent(tmp_path, monkeypatch):
    model = tmp_path / "m.onnx"
    model.write_bytes(b"x")
    seen = _capture_measure(monkeypatch, [_FakeResult("a", 0.002)])
    race_recipe.measure_model(
        model,
        [{"name": "a", "phase": "race"}],
        gnubg=tmp_path / "g.exe",
        progress=False,
        persistent=False,
        hint=True,
    )
    assert seen["persistent"] is False
    assert seen["hint"] is True


def test_compare_detects_race_improvement(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    phase_of = {c["name"]: c["phase"] for c in corpus["cases"]}
    control = [{"caseLosses": _losses(race=0.010), "phaseOf": phase_of}]
    treatment = [{"caseLosses": _losses(race=0.005), "phaseOf": phase_of}]
    rows = race_recipe.compare(control, treatment, resamples=200)
    assert rows["overall"]["ratio"] == pytest.approx(0.052 / 0.072)
    assert rows["race"]["ratio"] == pytest.approx(0.5)
    assert rows["contact"]["ratio"] == pytest.approx(1.0)


def test_compare_rejects_seed_mismatch(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    phase_of = {c["name"]: c["phase"] for c in corpus["cases"]}
    control = [{"caseLosses": _losses(), "phaseOf": phase_of}]
    treatment = [
        {"caseLosses": _losses(), "phaseOf": phase_of},
        {"caseLosses": _losses(), "phaseOf": phase_of},
    ]
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.compare(control, treatment, resamples=50)


def test_compare_rejects_different_case_sets(tmp_path):
    corpus = race_recipe.load_corpus(_corpus(tmp_path))
    phase_of = {c["name"]: c["phase"] for c in corpus["cases"]}
    control = [{"caseLosses": _losses(), "phaseOf": phase_of}]
    short = _losses()
    short.pop("race-00")
    treatment = [{"caseLosses": short, "phaseOf": phase_of}]
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.compare(control, treatment, resamples=50)


def test_pip_window_returns_sorted_pair():
    board = [0] * 26
    board[24] = 1
    board[1] = -1
    lo, hi = race_recipe.pip_window({"board": board})
    assert lo <= hi
    assert (lo, hi) == tuple(
        sorted((gnubg_er.pip_count(board, -1), gnubg_er.pip_count(board, 1)))
    )


def test_window_buckets_splits_by_pip(monkeypatch):
    cases = [
        {"name": "a", "phase": "race"},
        {"name": "b", "phase": "race"},
        {"name": "c", "phase": "race"},
    ]
    pips = {"a": (40, 60), "b": (4, 67), "c": (40, 200)}
    monkeypatch.setattr(race_recipe, "pip_window", lambda case: pips[case["name"]])
    out = race_recipe.window_buckets(cases, low=30, high=150)
    assert out == {"in": ["a"], "below": ["b"], "above": ["c"]}


def test_window_diagnosis_reports_ratio_per_bucket(monkeypatch):
    cases = [{"name": "a", "phase": "race"}, {"name": "b", "phase": "race"}]
    pips = {"a": (40, 60), "b": (4, 67)}
    monkeypatch.setattr(race_recipe, "pip_window", lambda case: pips[case["name"]])
    control = [{"caseLosses": {"a": 0.004, "b": 0.004}}]
    treatment = [{"caseLosses": {"a": 0.001, "b": 0.008}}]
    out = race_recipe.window_diagnosis(control, treatment, cases, low=30, high=150)
    assert out["phase"] == "race"
    assert out["buckets"]["in"]["cases"] == 1
    assert out["buckets"]["in"]["ratio"] == pytest.approx(0.25)
    assert out["buckets"]["below"]["ratio"] == pytest.approx(2.0)


def test_window_diagnosis_filters_phase(monkeypatch):
    cases = [{"name": "a", "phase": "race"}, {"name": "b", "phase": "contact"}]
    monkeypatch.setattr(race_recipe, "pip_window", lambda case: (40, 60))
    control = [{"caseLosses": {"a": 0.004, "b": 0.004}}]
    treatment = [{"caseLosses": {"a": 0.002, "b": 0.004}}]
    out = race_recipe.window_diagnosis(control, treatment, cases, low=30, high=150)
    assert out["buckets"]["in"]["cases"] == 1
    assert out["buckets"]["in"]["ratio"] == pytest.approx(0.5)


def test_verdict_accepts_when_overall_not_worse_and_race_improves():
    rows = {
        "overall": {"diff": -0.0001, "ciLow": -0.0002, "ciHigh": 0.0001, "ratio": 0.99},
        "race": {"ratio": 0.5},
    }
    out = race_recipe.verdict(rows)
    assert out["decision"] == "receteye-girer"
    assert out["overallWorse"] is False
    assert out["raceGain"] == pytest.approx(0.5)


def test_verdict_rejects_when_overall_significantly_worse():
    rows = {
        "overall": {"diff": 0.001, "ciLow": 0.0005, "ciHigh": 0.0015, "ratio": 1.2},
        "race": {"ratio": 0.5},
    }
    out = race_recipe.verdict(rows)
    assert out["decision"] == "receteye-girmez"
    assert out["overallWorse"] is True


def test_verdict_rejects_when_race_gain_too_small():
    rows = {
        "overall": {"diff": 0.0, "ciLow": -0.0001, "ciHigh": 0.0001, "ratio": 1.0},
        "race": {"ratio": 0.95},
    }
    out = race_recipe.verdict(rows)
    assert out["decision"] == "receteye-girmez"
    assert "yetersiz" in out["reason"]


def test_verdict_reports_missing_race_phase():
    rows = {"overall": {"diff": 0.0, "ciLow": -0.0001, "ciHigh": 0.0001, "ratio": 1.0}}
    out = race_recipe.verdict(rows)
    assert out["decision"] == "receteye-girmez"
    assert out["raceGain"] is None


def test_build_report_end_to_end(tmp_path):
    corpus = _corpus(tmp_path)
    for seed in ("seed0", "seed1"):
        _er(tmp_path, "control", seed, _losses(race=0.010))
        _er(tmp_path, "treatment", seed, _losses(race=0.005))
    report = race_recipe.build_report(
        tmp_path / "control", tmp_path / "treatment", corpus=corpus, resamples=200
    )
    assert report["controlSeeds"] == ["seed0", "seed1"]
    assert report["comparison"]["overall"]["seeds"] == 2
    assert report["verdict"]["decision"] == "receteye-girer"
    text = race_recipe.render_markdown(report)
    assert "control vs treatment" in text
    assert "receteye-girer" in text


def test_build_report_rejects_seed_mismatch(tmp_path):
    corpus = _corpus(tmp_path)
    _er(tmp_path, "control", "seed0", _losses())
    _er(tmp_path, "treatment", "seed0", _losses())
    _er(tmp_path, "treatment", "seed1", _losses())
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.build_report(
            tmp_path / "control", tmp_path / "treatment", corpus=corpus, resamples=50
        )


def test_load_seeds_rejects_missing_directory(tmp_path):
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe._load_seeds(tmp_path / "yok")


def test_load_seeds_rejects_payload_without_losses(tmp_path):
    directory = tmp_path / "control" / "seed0"
    directory.mkdir(parents=True)
    (directory / "er.json").write_text(json.dumps({"positions": 1}), encoding="utf-8")
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe._load_seeds(tmp_path / "control")


def test_decision_rule_is_fixed_text():
    assert "ancak ve ancak" in race_recipe.DECISION_RULE
    assert race_recipe.RACE_MIN_GAIN == 0.10


def _clustered_corpus(tmp_path: Path, *, games=4, per_game=5) -> Path:
    cases = []
    splits = {"test": []}
    for g in range(games):
        for i in range(per_game):
            name = "g%d-%02d" % (g, i)
            cases.append(
                {
                    "name": name,
                    "gameId": "game-%d" % g,
                    "phase": "contact",
                    "board": [0] * 26,
                    "turn": 1,
                }
            )
            splits["test"].append(name)
    path = tmp_path / "clustered.json"
    path.write_text(json.dumps({"cases": cases, "splits": splits}), encoding="utf-8")
    return path


def test_compare_reports_cluster_count_when_groups_given(tmp_path):
    corpus = race_recipe.load_corpus(_clustered_corpus(tmp_path))
    phase_of = {c["name"]: c["phase"] for c in corpus["cases"]}
    game_of = {c["name"]: c["gameId"] for c in corpus["cases"]}
    losses = {c["name"]: 0.01 for c in corpus["cases"]}
    control = [{"caseLosses": dict(losses), "phaseOf": phase_of}]
    treatment = [{"caseLosses": dict(losses), "phaseOf": phase_of}]
    rows = race_recipe.compare(control, treatment, resamples=100, groups=game_of)
    assert rows["overall"]["clusters"] == 4
    assert rows["overall"]["cases"] == 20
    plain = race_recipe.compare(control, treatment, resamples=100)
    assert plain["overall"]["clusters"] is None


def test_compare_rejects_incomplete_group_mapping(tmp_path):
    corpus = race_recipe.load_corpus(_clustered_corpus(tmp_path))
    phase_of = {c["name"]: c["phase"] for c in corpus["cases"]}
    losses = {c["name"]: 0.01 for c in corpus["cases"]}
    control = [{"caseLosses": dict(losses), "phaseOf": phase_of}]
    treatment = [{"caseLosses": dict(losses), "phaseOf": phase_of}]
    with pytest.raises(race_recipe.RaceRecipeError):
        race_recipe.compare(control, treatment, resamples=50, groups={"g0-00": "game-0"})


def test_build_report_uses_game_clusters_by_default(tmp_path):
    corpus = _clustered_corpus(tmp_path)
    losses = {"g%d-%02d" % (g, i): 0.01 for g in range(4) for i in range(5)}
    _er(tmp_path, "control", "seed0", losses)
    _er(tmp_path, "treatment", "seed0", losses)
    report = race_recipe.build_report(
        tmp_path / "control", tmp_path / "treatment", corpus=corpus, resamples=100
    )
    assert report["clusterBootstrap"] is True
    assert report["comparison"]["overall"]["clusters"] == 4
    plain = race_recipe.build_report(
        tmp_path / "control",
        tmp_path / "treatment",
        corpus=corpus,
        resamples=100,
        cluster=False,
    )
    assert plain["clusterBootstrap"] is False
    assert plain["comparison"]["overall"]["clusters"] is None


def test_render_markdown_states_bootstrap_unit(tmp_path):
    corpus = _clustered_corpus(tmp_path)
    losses = {"g%d-%02d" % (g, i): 0.01 for g in range(4) for i in range(5)}
    _er(tmp_path, "control", "seed0", losses)
    _er(tmp_path, "treatment", "seed0", losses)
    report = race_recipe.build_report(
        tmp_path / "control", tmp_path / "treatment", corpus=corpus, resamples=100
    )
    text = race_recipe.render_markdown(report)
    assert "Bootstrap birimi: **oyun (kume)**" in text
    assert "Kume sayisi: **4** oyun" in text
    plain = race_recipe.build_report(
        tmp_path / "control",
        tmp_path / "treatment",
        corpus=corpus,
        resamples=100,
        cluster=False,
    )
    assert "Bootstrap birimi: **vaka (kume yok sayilir)**" in race_recipe.render_markdown(plain)