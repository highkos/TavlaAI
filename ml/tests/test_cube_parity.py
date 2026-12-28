"""F8-13: C#-Python kup agi paritesi fixture testleri.

``ml/cube_parity.py`` depoya islenmis ``ml/artifacts/cube/cube_parity.json``
dosyasini uretir; C# tarafi (``CubeNetTests``) bu dosyayi okur. Bu testler
ureticinin **deterministik** ve **baglam dengeli** oldugunu dogrular.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import cube_net
import cube_parity as P

REPO_ROOT = Path(__file__).resolve().parents[2]
FIXTURE = REPO_ROOT / "ml" / "artifacts" / "cube" / "cube_parity.json"
CORPUS = REPO_ROOT / "ml" / "artifacts" / "cube_corpus.json"
MODEL = REPO_ROOT / "ml" / "artifacts" / "cube" / "model.onnx"


def _case(name="c1", match_length=0, cube_owner=0, turn=1):
    return {
        "name": name,
        "board": [0] * 26,
        "turn": turn,
        "whiteOff": 0,
        "blackOff": 0,
        "matchLength": match_length,
        "whiteScore": 0,
        "blackScore": 0,
        "isCrawfordGame": False,
        "cubeValue": 1,
        "cubeOwner": cube_owner,
    }


# ----------------------------------------------------------------------
# Baglam ve secim
# ----------------------------------------------------------------------


def test_context_uses_match_length_owner_and_turn():
    """Baglam anahtari kup kararini etkileyen uc alandan olusmali."""
    assert P._context(_case(match_length=5, cube_owner=-1, turn=1)) == (5, -1, 1)


def test_context_defaults_when_fields_missing():
    """Eksik alanlar 0/0/+1'e dusmeli (korpus sozlesmesi)."""
    assert P._context({"board": [0] * 26}) == (0, 0, 1)


def test_select_cases_takes_per_context():
    """Her baglamdan tam ``per_context`` vaka secilmeli."""
    cases = [_case("a", 0, 0, 1), _case("b", 0, 0, 1), _case("c", 0, 0, 1),
             _case("d", 5, 0, 1), _case("e", 5, 0, 1)]
    picked = P.select_cases(cases, 2)
    assert [c["name"] for c in picked] == ["a", "b", "d", "e"]


def test_select_cases_is_deterministic():
    """Ayni korpus her zaman ayni secimi vermeli."""
    cases = [_case(str(i), i % 3, 0, 1) for i in range(30)]
    assert P.select_cases(cases, 2) == P.select_cases(cases, 2)


def test_select_cases_rejects_non_positive():
    """``per_context < 1`` hata vermeli."""
    with pytest.raises(ValueError):
        P.select_cases([_case()], 0)


# ----------------------------------------------------------------------
# Fixture sozlesmesi
# ----------------------------------------------------------------------


@pytest.mark.skipif(not FIXTURE.is_file(), reason="fixture yok")
def test_fixture_declares_contract():
    """Fixture kup agi sozlesmesini tasimali."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert data["version"] == P.PARITY_VERSION
    assert data["cubeNetVersion"] == cube_net.CUBE_NET_VERSION
    assert data["normalizedCube"] == cube_net.NORMALIZED_CUBE
    assert data["targetOrder"] == list(cube_net.NET_TARGET_ORDER)
    assert data["count"] == len(data["cases"])


@pytest.mark.skipif(not FIXTURE.is_file(), reason="fixture yok")
def test_fixture_cases_are_well_formed():
    """Her vaka 221'lik vektor ve iki sonlu equity tasimali."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for case in data["cases"]:
        assert len(case["vector"]) == 221, case["name"]
        assert len(case["board"]) == 26, case["name"]
        assert case["turn"] in (1, -1), case["name"]
        assert case["noDouble"] == case["noDouble"], case["name"]  # NaN degil
        assert case["doubleTake"] == case["doubleTake"], case["name"]


@pytest.mark.skipif(not FIXTURE.is_file(), reason="fixture yok")
def test_fixture_covers_every_context_twice():
    """Her mac baglami fixture'da 2'ser kez bulunmali."""
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    counts = {}
    for case in data["cases"]:
        key = P._context(case)
        counts[key] = counts.get(key, 0) + 1
    assert counts, "fixture bos"
    assert set(counts.values()) == {P.DEFAULT_PER_CONTEXT}, counts


@pytest.mark.skipif(not FIXTURE.is_file(), reason="fixture yok")
def test_fixture_equities_are_finite_and_in_cubeful_range():
    """Kup equity'leri sonlu olmali; cubeful equity 1,0 ile sinirli degildir.

    F8-50.39: gnubg cubeful equity ilerideki kup cevirmelerini de sayar,
    bu yuzden ``doubleTake`` 1,0'i asabilir (etiketlerde -6,9..+6,2).
    Eski antisimetrik ag cikisi tanh ile sinirliydi ve bu test yanlislikla
    "1,0'i asmaz" varsayimini dogruluyordu.
    """
    data = json.loads(FIXTURE.read_text(encoding="utf-8"))
    for case in data["cases"]:
        assert abs(case["noDouble"]) < 10.0, case["name"]
        assert abs(case["doubleTake"]) < 10.0, case["name"]


# ----------------------------------------------------------------------
# Uretim ve CLI
# ----------------------------------------------------------------------


@pytest.mark.skipif(not (CORPUS.is_file() and MODEL.is_file()), reason="korpus/model yok")
def test_build_parity_matches_committed_fixture():
    """Uretici, depoya islenmis fixture'i birebir yeniden uretmeli."""
    built = P.build_parity(CORPUS, MODEL, P.DEFAULT_PER_CONTEXT)
    committed = json.loads(FIXTURE.read_text(encoding="utf-8"))
    assert built["count"] == committed["count"]
    assert [c["name"] for c in built["cases"]] == [c["name"] for c in committed["cases"]]
    for a, b in zip(built["cases"], committed["cases"]):
        assert a["vector"] == b["vector"], a["name"]
        assert a["noDouble"] == pytest.approx(b["noDouble"], abs=1e-6), a["name"]
        assert a["doubleTake"] == pytest.approx(b["doubleTake"], abs=1e-6), a["name"]


@pytest.mark.skipif(not (CORPUS.is_file() and MODEL.is_file()), reason="korpus/model yok")
def test_cli_writes_fixture(tmp_path):
    """CLI cikti dosyasini yazmali ve 0 dondurmeli."""
    out = tmp_path / "parity.json"
    rc = P.main(["--out", str(out), "--per-context", "1"])
    assert rc == 0
    data = json.loads(out.read_text(encoding="utf-8"))
    assert data["count"] > 0
    assert set(data["targetOrder"]) == set(cube_net.NET_TARGET_ORDER)


def test_cli_rejects_missing_corpus(tmp_path):
    """Olmayan korpus 2 ile donmeli."""
    rc = P.main(["--corpus", str(tmp_path / "nope.json"), "--out", str(tmp_path / "o.json")])
    assert rc == 2
