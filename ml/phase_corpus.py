"""F8-19 -- Faz dengeli taban korpus ureteci.

F8-18'in kok nedeni **kapsam**tir: 100K taban korpusunda ``bearoff`` %1,4,
``race`` %0,8. ``ACTIVE_OFF + OPP_OFF`` ozelligi aday satirlarinin
%98,91'inde sifirdir, yani modelin govdesi tas toplama durumunu pratikte
hic gormemistir. Bu yuzden 4.000 satirlik bir oyun sonu eklemesi bile
ozellik dagilimini degistirip paylasilan govdeyi bozuyor (F8-18.9).

Bu modul taban korpusu **faz paylarina gore katmanli** uretir. Tasarim
ilkesi: her fazin **kaynagi degismez**, yalnizca **karisim orani**
degisir. Boylece iki korpus arasindaki tek fark faz kapsamidir.

* ``contact`` / ``bar`` / ``closed`` -- rastgele oyun havuzundan
  (``refgen.random_positions``, ``max_plies=40``). 100K korpusuyla
  **birebir ayni kaynak**.
* ``race`` -- :func:`race_corpus.sample_race_board` (pip 30..150) ve
  :func:`race_corpus.sample_endgame_board` (pip 1..30) karisimi.
  Rastgele oyun yaris uretmez (F8-15.5).
* ``bearoff`` -- :func:`race_corpus.sample_bearoff_board` (tek tarafli,
  F8-18) ve :func:`sample_two_sided_bearoff_board` (iki tarafli, yeni)
  karisimi. Iki tarafli bearoff ``OPP_OFF`` ozelligini de kapsar; tek
  tarafli yalnizca ``ACTIVE_OFF``'u kapsar.

Hedef paylar **olculur**, varsayilmaz: ``REAL_PHASE_SHARES`` gnubg 2-ply
kendine karsi oyunlardan gelir (``artifacts/f819_gnubg_phase_reference.json``).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path
from typing import Any, Iterable, Sequence

ML_DIR = Path(__file__).resolve().parent
if str(ML_DIR) not in sys.path:
    sys.path.insert(0, str(ML_DIR))
if str(ML_DIR / "runs" / "capacity30k" / "remote_stage") not in sys.path:
    sys.path.insert(0, str(ML_DIR / "runs" / "capacity30k" / "remote_stage"))

import race_corpus as RC  # noqa: E402
import tools.reference_gen as refgen  # noqa: E402

PHASE_CORPUS_VERSION = 1

#: Fazlar (``er_harness.classify_phase`` ile ayni kume).
PHASES = ("contact", "bar", "bearoff", "race", "closed")

#: Referans faz paylari: **gnubg 2-ply kendine karsi** (40 oyun, 3.599
#: pozisyon, ``artifacts/f819_gnubg_phase_reference.json``). En guclu
#: elimizdeki "gercek oyun" vekilidir.
REAL_PHASE_SHARES = {
    "contact": 0.4601,
    "bar": 0.3954,
    "bearoff": 0.0942,
    "race": 0.0503,
    "closed": 0.0000,
}

#: Ikinci olcum: **model kendine karsi** (600 oyun, 30.575 pozisyon).
#:
#: Iki olcum ``contact`` ve ``race`` icin ortusur; ``bar`` ve ``bearoff``
#: icin ayrisir (gnubg daha cok bar, model daha cok bearoff goruyor).
#: Fark, oyun gucunun farkindan gelir: gnubg daha cok vurur (bar), model
#: daha erken toplar (bearoff). Hangi dagilim "dogru" sorusunun tek
#: cevabi yok; model her ikisiyle de oynayacagi icin hedef **ortalamadir**.
MODEL_SELFPLAY_SHARES = {
    "contact": 0.4300,
    "bar": 0.3230,
    "bearoff": 0.1800,
    "race": 0.0640,
    "closed": 0.0030,
}

#: Varsayilan hedef paylar (toplam 1.0): iki olcumun ortalamasi.
#:
#: ``closed`` **disarida**: gercek oyunda <= %0,3 ve rastgele oyun onu
#: pratikte hic uretmiyor (100K korpusunda %0,0; 6.408 pozisyonluk havuzda
#: 0). Kontenjani diger fazlara devredilir. Sentetik bir ``closed``
#: ornekleyicisi eklemek F8-18'in hatasini tekrarlardi: paylasilan govdeyi
#: gercek olmayan bir dagilima cekmek. Kapsam boslugu olarak kayitli.
DEFAULT_TARGET_SHARES = {
    "contact": 0.4455,
    "bar": 0.3595,
    "bearoff": 0.1375,
    "race": 0.0575,
    "closed": 0.0000,
}

#: Rastgele oyun havuzunun istenen sayiya orani. ``bar`` payi havuzdaki
#: payindan yuksek olabildigi icin havuz buyuk tutulur.
DEFAULT_POOL_FACTOR = 4.0

#: Yaris uretiminin ne kadari oyun sonu yarisi olsun (pip < 30).
DEFAULT_RACE_ENDGAME_SHARE = 0.30

#: Bearoff uretiminin ne kadari iki tarafli olsun.
DEFAULT_BEAROFF_TWO_SIDED_SHARE = 0.50

#: Iki tarafli bearoff icin pip farki siniri (F8-18.2 ile ayni gerekce).
BEAROFF_MAX_PIP_GAP = RC.BEAROFF_MAX_PIP_GAP

DEFAULT_SEED = 19
DEFAULT_COUNT = 90_000
DEFAULT_MAX_PLIES = 40
DEFAULT_OUT = ML_DIR / "artifacts" / "phase_corpus_v1.json.gz"


class PhaseCorpusError(ValueError):
    """Faz korpusu girdisi gecersiz."""


def _dice(rng: random.Random) -> list[int]:
    """Zar; cift zarda dort ayni deger (Faz 1 sozlesmesi)."""
    d1 = rng.randint(1, 6)
    d2 = rng.randint(1, 6)
    return [d1, d1, d1, d1] if d1 == d2 else sorted([d1, d2])


def sample_two_sided_bearoff_board(
    rng: random.Random,
    *,
    max_pip_gap: int = BEAROFF_MAX_PIP_GAP,
) -> list[int] | None:
    """Iki tarafli bearoff: **her iki taraf da** tas toplama modunda.

    F8-18'in tek tarafli ornekleyicisi yalnizca ``ACTIVE_OFF`` ozelligini
    kapsar; rakip hala tahtada oldugu icin ``OPP_OFF`` sifir kalir. Bu
    ornekleyici ikisini birden kapsar.

    Kurallar:
    * Beyaz tamamen 19..24'te, Siyah tamamen 1..6'da (``is_bear_off_mode``
      iki taraf icin de dogru).
    * Her iki tarafta en az 1 tas tahtada (oyun bitmemis).
    * Pip farki ``max_pip_gap`` ile sinirli; sinirsiz uretimde oyun karar
      verilmis olur ve deger hedefi doyar (F8-18.2).
    * Tahta %50 olasilikla aynalanir.
    """
    white_off = rng.randint(0, 13)
    black_off = rng.randint(0, 13)
    white_total = 15 - white_off
    black_total = 15 - black_off
    if white_total < 1 or black_total < 1:
        return None
    white_points = list(range(19, 25))
    black_points = list(range(1, 7))
    if len(white_points) * RC.MAX_PER_POINT < white_total:
        return None
    if len(black_points) * RC.MAX_PER_POINT < black_total:
        return None

    board = [0] * 26
    for point, count in RC._distribute(rng, white_points, white_total).items():
        board[point] += count
    for point, count in RC._distribute(rng, black_points, black_total).items():
        board[point] -= count

    if not refgen.is_bear_off_mode(board, 1):
        return None
    if not refgen.is_bear_off_mode(board, -1):
        return None
    if abs(RC.pip_count(board, 1) - RC.pip_count(board, -1)) > max_pip_gap:
        return None
    if rng.random() < 0.5:
        board = RC.mirror_board(board)
    return board


def _random_play_pool(
    rng: random.Random, count: int, *, max_plies: int
) -> list[tuple[list[int], int, list[int], int, int]]:
    """Rastgele oyun havuzu (100K korpusuyla ayni kaynak)."""
    if count <= 0:
        return []
    return refgen.random_positions(rng, count, max_plies=max_plies)


def _position(board: Sequence[int], turn: int, dice: Sequence[int]) -> dict[str, Any]:
    from er_harness import classify_phase  # noqa: PLC0415

    return {
        "board": list(board),
        "turn": int(turn),
        "dice": list(dice),
        "whiteOff": RC.borne_off(board, 1),
        "blackOff": RC.borne_off(board, -1),
        "whitePips": RC.pip_count(board, 1),
        "blackPips": RC.pip_count(board, -1),
        "phase": classify_phase(board, turn),
    }


def _sample_race(rng: random.Random, endgame_share: float) -> dict[str, Any] | None:
    if rng.random() < endgame_share:
        board = RC.sample_endgame_board(rng)
    else:
        board = RC.sample_race_board(rng)
    if board is None:
        return None
    turn = 1 if rng.random() < 0.5 else -1
    position = _position(board, turn, _dice(rng))
    return position if position["phase"] == "race" else None


def _sample_bearoff(
    rng: random.Random, two_sided_share: float
) -> dict[str, Any] | None:
    if rng.random() < two_sided_share:
        board = sample_two_sided_bearoff_board(rng)
        if board is None:
            return None
        turn = 1 if rng.random() < 0.5 else -1
    else:
        board = RC.sample_bearoff_board(rng)
        if board is None:
            return None
        turn = RC.bearoff_turn(board)
    position = _position(board, turn, _dice(rng))
    return position if position["phase"] == "bearoff" else None


def normalize_shares(shares: dict[str, float]) -> dict[str, float]:
    """Paylari dogrular ve 1.0'a normalize eder."""
    unknown = set(shares) - set(PHASES)
    if unknown:
        raise PhaseCorpusError("bilinmeyen faz: %s" % (sorted(unknown),))
    if not shares:
        raise PhaseCorpusError("paylar bos olamaz")
    for phase, value in shares.items():
        if value < 0.0:
            raise PhaseCorpusError("%s payi negatif: %r" % (phase, value))
    total = sum(shares.values())
    if total <= 0.0:
        raise PhaseCorpusError("paylar toplami pozitif olmali")
    return {phase: value / total for phase, value in shares.items()}


def quotas(count: int, shares: dict[str, float]) -> dict[str, int]:
    """Her faz icin hedef pozisyon sayisi (en buyuk kalan yontemi).

    Kalan kontenjan **yalnizca payi pozitif** fazlara dagitilir; sifir payli
    bir faz (varsayilan ``closed``) asla pozisyon almaz. Kalan sayisi faz
    sayisini asabildigi icin dagitim donguseldir.
    """
    normalized = normalize_shares(shares)
    raw = {phase: count * share for phase, share in normalized.items()}
    out = {phase: int(value) for phase, value in raw.items()}
    remainder = count - sum(out.values())
    order = sorted(
        (phase for phase in raw if normalized[phase] > 0.0),
        key=lambda phase: (raw[phase] - out[phase], normalized[phase]),
        reverse=True,
    )
    index = 0
    while remainder > 0 and order:
        out[order[index % len(order)]] += 1
        remainder -= 1
        index += 1
    return out


def generate_phase_positions(
    count: int,
    *,
    seed: int = DEFAULT_SEED,
    shares: dict[str, float] | None = None,
    max_plies: int = DEFAULT_MAX_PLIES,
    pool_factor: float = DEFAULT_POOL_FACTOR,
    race_endgame_share: float = DEFAULT_RACE_ENDGAME_SHARE,
    bearoff_two_sided_share: float = DEFAULT_BEAROFF_TWO_SIDED_SHARE,
    max_attempts: int | None = None,
) -> list[dict[str, Any]]:
    """``count`` adet faz dengeli pozisyon uretir.

    ``contact`` / ``bar`` / ``closed`` rastgele oyun havuzundan **filtrelenir**;
    ``race`` ve ``bearoff`` dogrudan orneklenir. Havuz, istenen sayinin
    ``pool_factor`` kati kadar uretilir; bir fazda kontenjan dolmazsa
    :class:`PhaseCorpusError` yukselir (sessizce eksik birakilmaz).
    """
    if count <= 0:
        raise PhaseCorpusError("count pozitif olmali: %r" % (count,))
    target = quotas(count, shares or DEFAULT_TARGET_SHARES)
    rng = random.Random(seed)
    seen: set[tuple] = set()
    out: list[dict[str, Any]] = []

    # 1) Rastgele oyun havuzundan contact / bar / closed.
    play_phases = [p for p in ("contact", "bar", "closed") if target.get(p, 0) > 0]
    if play_phases:
        need = sum(target[p] for p in play_phases)
        pool_size = int(need * max(1.0, pool_factor))
        pool = _random_play_pool(rng, pool_size, max_plies=max_plies)
        buckets: dict[str, list[dict[str, Any]]] = {p: [] for p in play_phases}
        for board, turn, dice, _wo, _bo in pool:
            position = _position(board, turn, dice)
            phase = position["phase"]
            if phase in buckets and len(buckets[phase]) < target[phase]:
                key = tuple(board)
                if key in seen:
                    continue
                seen.add(key)
                buckets[phase].append(position)
            if all(len(buckets[p]) >= target[p] for p in play_phases):
                break
        short = {p: target[p] - len(buckets[p]) for p in play_phases if len(buckets[p]) < target[p]}
        if short:
            raise PhaseCorpusError(
                "rastgele oyun havuzu yetersiz: %s (havuz %d)"
                % (short, len(pool))
            )
        for phase in play_phases:
            out.extend(buckets[phase])

    # 2) Yaris ve bearoff dogrudan orneklenir.
    for phase, sampler in (
        ("race", lambda: _sample_race(rng, race_endgame_share)),
        ("bearoff", lambda: _sample_bearoff(rng, bearoff_two_sided_share)),
    ):
        want = target.get(phase, 0)
        if want <= 0:
            continue
        limit = max_attempts if max_attempts is not None else want * 400
        got = 0
        attempts = 0
        while got < want and attempts < limit:
            attempts += 1
            position = sampler()
            if position is None:
                continue
            key = tuple(position["board"])
            if key in seen:
                continue
            seen.add(key)
            out.append(position)
            got += 1
        if got < want:
            raise PhaseCorpusError(
                "%s: %d/%d pozisyon uretilemedi (%d deneme)" % (phase, got, want, attempts)
            )

    rng.shuffle(out)
    return out


def phase_histogram(positions: Iterable[dict[str, Any]]) -> dict[str, int]:
    """Faz sayimlari."""
    counts = {phase: 0 for phase in PHASES}
    for position in positions:
        counts[position["phase"]] = counts.get(position["phase"], 0) + 1
    return counts


def phase_shares(positions: Sequence[dict[str, Any]]) -> dict[str, float]:
    """Faz paylari (toplam 1.0); bos girdide sifir."""
    counts = phase_histogram(positions)
    total = sum(counts.values())
    if total == 0:
        return {phase: 0.0 for phase in PHASES}
    return {phase: counts[phase] / total for phase in PHASES}


def check_phase_corpus(
    corpus: dict[str, Any], *, tolerance: float = 0.01, min_count: int = 1
) -> list[str]:
    """Korpus tutarlilik denetimi; ihlalleri metin olarak dondurur."""
    violations: list[str] = []
    positions = corpus.get("positions", [])
    if len(positions) < min_count:
        violations.append("pozisyon: %d < %d" % (len(positions), min_count))
    seen: set[tuple] = set()
    for index, position in enumerate(positions):
        board = position["board"]
        if len(board) != 26:
            violations.append("%d: tahta uzunlugu %d" % (index, len(board)))
            continue
        total = sum(abs(int(c)) for c in board)
        white_off = int(position.get("whiteOff") or 0)
        black_off = int(position.get("blackOff") or 0)
        if total + white_off + black_off != 30:
            violations.append(
                "%d: tas sayisi %d (toplanmis %d+%d)" % (index, total, white_off, black_off)
            )
        if RC.borne_off(board, 1) != white_off:
            violations.append("%d: whiteOff uyusmuyor" % index)
        if RC.borne_off(board, -1) != black_off:
            violations.append("%d: blackOff uyusmuyor" % index)
        if position.get("whitePips") != RC.pip_count(board, 1):
            violations.append("%d: whitePips uyusmuyor" % index)
        if position.get("blackPips") != RC.pip_count(board, -1):
            violations.append("%d: blackPips uyusmuyor" % index)
        key = tuple(board)
        if key in seen:
            violations.append("%d: yinelenen tahta" % index)
        seen.add(key)
        if position.get("phase") not in PHASES:
            violations.append("%d: faz %r" % (index, position.get("phase")))
    target = corpus.get("targetShares") or {}
    if target:
        actual = phase_shares(positions)
        for phase, want in target.items():
            if abs(actual.get(phase, 0.0) - float(want)) > tolerance:
                violations.append(
                    "%s payi %.4f, hedef %.4f (tolerans %.4f)"
                    % (phase, actual.get(phase, 0.0), float(want), tolerance)
                )
    return violations


def build_phase_corpus(
    count: int = DEFAULT_COUNT,
    *,
    seed: int = DEFAULT_SEED,
    shares: dict[str, float] | None = None,
    max_plies: int = DEFAULT_MAX_PLIES,
    pool_factor: float = DEFAULT_POOL_FACTOR,
    race_endgame_share: float = DEFAULT_RACE_ENDGAME_SHARE,
    bearoff_two_sided_share: float = DEFAULT_BEAROFF_TWO_SIDED_SHARE,
) -> dict[str, Any]:
    """Faz dengeli korpusu uretir (etiketleme yok)."""
    normalized = normalize_shares(shares or DEFAULT_TARGET_SHARES)
    positions = generate_phase_positions(
        count,
        seed=seed,
        shares=normalized,
        max_plies=max_plies,
        pool_factor=pool_factor,
        race_endgame_share=race_endgame_share,
        bearoff_two_sided_share=bearoff_two_sided_share,
    )
    return {
        "version": PHASE_CORPUS_VERSION,
        "kind": "phase",
        "seed": seed,
        "maxPlies": int(max_plies),
        "poolFactor": float(pool_factor),
        "raceEndgameShare": float(race_endgame_share),
        "bearoffTwoSidedShare": float(bearoff_two_sided_share),
        "targetShares": normalized,
        "actualShares": phase_shares(positions),
        "histogram": phase_histogram(positions),
        "positions": positions,
    }


def write_positions_file(path: str | Path, positions: Sequence[dict[str, Any]]) -> None:
    """``label-policy --positions-file`` girdisini yazar.

    Bicim: ``[[board, turn, dice, whiteOff, blackOff], ...]``. Bu, korpustan
    bagimsiz en kucuk sozlesmedir; etiketleyici yalnizca bunu okur.
    """
    payload = [
        [list(p["board"]), int(p["turn"]), list(p["dice"]), int(p["whiteOff"]), int(p["blackOff"])]
        for p in positions
    ]
    Path(path).parent.mkdir(parents=True, exist_ok=True)
    Path(path).write_text(json.dumps(payload), encoding="utf-8")


def read_positions_file(path: str | Path) -> list[tuple[list[int], int, list[int], int, int]]:
    """``write_positions_file`` ciktisini okur."""
    raw = json.loads(Path(path).read_text(encoding="utf-8"))
    out: list[tuple[list[int], int, list[int], int, int]] = []
    for index, entry in enumerate(raw):
        if len(entry) != 5:
            raise PhaseCorpusError("%d: 5 alan bekleniyordu, %d var" % (index, len(entry)))
        board, turn, dice, white_off, black_off = entry
        out.append(
            ([int(c) for c in board], int(turn), [int(d) for d in dice], int(white_off), int(black_off))
        )
    return out


# ----------------------------------------------------------------------
# Mevcut etiketleri yeniden kullanma (F8-19.11)
# ----------------------------------------------------------------------


def position_phases(dataset) -> list[str]:
    """``PolicyDataset`` icindeki her **pozisyonun** fazi.

    Faz, en iyi adayin vektorunden okunur: ayni pozisyonun tum adaylari
    ayni tahtayi tasir, dolayisiyla herhangi biri yeterlidir. En iyi aday
    kullanilir cunku ``phase_stats`` de oyle yapiyor ve iki olcum
    karsilastirilabilir kalmali.
    """
    import numpy as np  # noqa: PLC0415

    import phase_experts  # noqa: PLC0415

    phases = phase_experts.phases_of_vectors(dataset.x, 1)
    offsets = np.asarray(dataset.offsets, dtype=np.int64)
    best = np.asarray(dataset.best, dtype=np.int64)
    return [str(p) for p in phases[offsets[:-1] + best]]


def plan_reuse(
    dataset,
    *,
    count: int,
    shares: dict[str, float] | None = None,
    seed: int = DEFAULT_SEED,
    keep_all: bool = False,
) -> dict[str, Any]:
    """Mevcut etiketlerden hangi pozisyonlarin **yeniden kullanilacagini** secer.

    F8-19.11: 100K korpusunun ``contact`` ve ``bar`` etiketleri zaten
    dogru kaynaktan geliyor; onlari yeniden etiketlemek 9,5 saatlik
    isin %70'ini bosa harcamak olur. Yalnizca **eksik** fazlar icin yeni
    pozisyon uretilir.

    ``keep_all=True`` (F8-20): mevcut stogun **tamami** korunur ve hedef
    kota yalnizca **alt sinir** olarak kullanilir. F8-19'da ``bar`` kotasi
    stogun altinda kaldigi icin 67.486 -> 35.961 kesilmisti. F8-20 bu modla
    kesmeyi kaldirdi ve ``bar`` ER'sinin **degismedigini** gosterdi; yani
    kesme bar regresyonunun nedeni degildi (``PHASES.md`` §72,
    ``ASSUMPTIONS.md`` F8-20.3). Bu mod "kapsam ekle" ile "yeniden
    dengele" islemlerini birbirinden ayirir.

    Donus: ``{"quotas", "available", "reuse", "new", "reuseIndices"}``.
    ``reuseIndices`` faz basina **sirali** indeks listesidir; ``new`` ise
    faz basina etiketlenecek pozisyon sayisidir.
    """
    import numpy as np  # noqa: PLC0415

    target = quotas(count, shares or DEFAULT_TARGET_SHARES)
    phases = position_phases(dataset)
    rng = np.random.default_rng(seed)
    reuse: dict[str, list[int]] = {}
    available: dict[str, int] = {}
    new: dict[str, int] = {}
    for phase in PHASES:
        indices = [i for i, value in enumerate(phases) if value == phase]
        available[phase] = len(indices)
        want = target.get(phase, 0)
        if want <= 0 and not keep_all:
            reuse[phase] = []
            new[phase] = 0
            continue
        if keep_all:
            reuse[phase] = indices
            new[phase] = max(0, want - len(indices))
        elif len(indices) <= want:
            reuse[phase] = indices
            new[phase] = want - len(indices)
        else:
            picked = rng.permutation(len(indices))[:want]
            reuse[phase] = sorted(indices[int(i)] for i in picked)
            new[phase] = 0
    return {
        "count": int(count),
        "seed": int(seed),
        "keepAll": bool(keep_all),
        "targetShares": normalize_shares(shares or DEFAULT_TARGET_SHARES),
        "quotas": target,
        "available": available,
        "reuse": {phase: len(v) for phase, v in reuse.items()},
        "new": new,
        "reuseIndices": reuse,
    }


def generate_missing_positions(
    plan: dict[str, Any],
    *,
    seed: int = DEFAULT_SEED,
    max_plies: int = DEFAULT_MAX_PLIES,
    pool_factor: float = DEFAULT_POOL_FACTOR,
    race_endgame_share: float = DEFAULT_RACE_ENDGAME_SHARE,
    bearoff_two_sided_share: float = DEFAULT_BEAROFF_TWO_SIDED_SHARE,
) -> list[dict[str, Any]]:
    """``plan``'daki ``new`` sayilari kadar **yalnizca eksik** pozisyon uretir."""
    new = {phase: int(n) for phase, n in plan["new"].items() if int(n) > 0}
    if not new:
        return []
    total = sum(new.values())
    rng = random.Random(seed)
    seen: set[tuple] = set()
    out: list[dict[str, Any]] = []

    play_phases = [p for p in ("contact", "bar", "closed") if new.get(p, 0) > 0]
    if play_phases:
        need = sum(new[p] for p in play_phases)
        pool = _random_play_pool(rng, int(need * max(1.0, pool_factor)), max_plies=max_plies)
        buckets: dict[str, list[dict[str, Any]]] = {p: [] for p in play_phases}
        for board, turn, dice, _wo, _bo in pool:
            position = _position(board, turn, dice)
            phase = position["phase"]
            if phase in buckets and len(buckets[phase]) < new[phase]:
                key = tuple(board)
                if key in seen:
                    continue
                seen.add(key)
                buckets[phase].append(position)
            if all(len(buckets[p]) >= new[p] for p in play_phases):
                break
        short = {p: new[p] - len(buckets[p]) for p in play_phases if len(buckets[p]) < new[p]}
        if short:
            raise PhaseCorpusError("rastgele oyun havuzu yetersiz: %s" % (short,))
        for phase in play_phases:
            out.extend(buckets[phase])

    for phase, sampler in (
        ("race", lambda: _sample_race(rng, race_endgame_share)),
        ("bearoff", lambda: _sample_bearoff(rng, bearoff_two_sided_share)),
    ):
        want = new.get(phase, 0)
        if want <= 0:
            continue
        got = 0
        attempts = 0
        limit = want * 400
        while got < want and attempts < limit:
            attempts += 1
            position = sampler()
            if position is None:
                continue
            key = tuple(position["board"])
            if key in seen:
                continue
            seen.add(key)
            out.append(position)
            got += 1
        if got < want:
            raise PhaseCorpusError(
                "%s: %d/%d pozisyon uretilemedi (%d deneme)" % (phase, got, want, attempts)
            )

    rng.shuffle(out)
    assert len(out) == total
    return out


def combine_reuse(
    dataset,
    plan: dict[str, Any],
    new_dataset,
    *,
    meta: dict[str, Any] | None = None,
):
    """Yeniden kullanilan pozisyonlar + yeni etiketlenmis pozisyonlari birlestirir."""
    import numpy as np  # noqa: PLC0415

    import gnubg_distill  # noqa: PLC0415

    indices: list[int] = []
    for phase in PHASES:
        indices.extend(plan["reuseIndices"].get(phase, []))
    indices = sorted(set(int(i) for i in indices))
    reused = dataset.subset(np.asarray(indices, dtype=np.int64))
    parts = [reused]
    if new_dataset is not None and len(new_dataset) > 0:
        parts.append(new_dataset)
    return gnubg_distill.concat_policy_datasets(
        parts, meta=dict(meta or {"phaseBalanced": True})
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Faz dengeli taban korpus (F8-19)")
    sub = parser.add_subparsers(dest="command", required=True)

    gen = sub.add_parser("generate", help="korpus uret")
    gen.add_argument("--count", type=int, default=DEFAULT_COUNT)
    gen.add_argument("--seed", type=int, default=DEFAULT_SEED)
    gen.add_argument("--out", type=Path, default=DEFAULT_OUT)
    gen.add_argument("--positions-out", type=Path, default=None,
                     help="label-policy --positions-file girdisi de yazilsin")
    gen.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    gen.add_argument("--pool-factor", type=float, default=DEFAULT_POOL_FACTOR)
    gen.add_argument("--race-endgame-share", type=float, default=DEFAULT_RACE_ENDGAME_SHARE)
    gen.add_argument("--bearoff-two-sided-share", type=float, default=DEFAULT_BEAROFF_TWO_SIDED_SHARE)
    gen.add_argument("--quiet", action="store_true")

    chk = sub.add_parser("check", help="korpusu denetle")
    chk.add_argument("--corpus", type=Path, default=DEFAULT_OUT)
    chk.add_argument("--tolerance", type=float, default=0.01)

    pl = sub.add_parser(
        "plan", help="mevcut etiketlerden yeniden kullanim plani cikar (F8-19.11)"
    )
    pl.add_argument("--data", type=Path, required=True, help="mevcut politika npz")
    pl.add_argument("--count", type=int, default=DEFAULT_COUNT)
    pl.add_argument("--seed", type=int, default=DEFAULT_SEED)
    pl.add_argument(
        "--keep-all",
        action="store_true",
        help="mevcut stogun tamamini koru; kota yalnizca alt sinir olsun (F8-20)",
    )
    pl.add_argument("--out", type=Path, required=True, help="plan.json")
    pl.add_argument(
        "--positions-out",
        type=Path,
        default=None,
        help="yalnizca **eksik** pozisyonlarin listesi (label-policy girdisi)",
    )
    pl.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    pl.add_argument("--pool-factor", type=float, default=DEFAULT_POOL_FACTOR)
    pl.add_argument("--race-endgame-share", type=float, default=DEFAULT_RACE_ENDGAME_SHARE)
    pl.add_argument(
        "--bearoff-two-sided-share", type=float, default=DEFAULT_BEAROFF_TWO_SIDED_SHARE
    )
    pl.add_argument("--quiet", action="store_true")

    cb = sub.add_parser("combine", help="yeniden kullanilan + yeni etiketleri birlestir")
    cb.add_argument("--data", type=Path, required=True, help="mevcut politika npz")
    cb.add_argument("--plan", type=Path, required=True)
    cb.add_argument("--new", type=Path, default=None, help="yeni etiketlenmis npz")
    cb.add_argument("--out", type=Path, required=True)
    cb.add_argument("--quiet", action="store_true")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    if args.command == "generate":
        corpus = build_phase_corpus(
            args.count,
            seed=args.seed,
            max_plies=args.max_plies,
            pool_factor=args.pool_factor,
            race_endgame_share=args.race_endgame_share,
            bearoff_two_sided_share=args.bearoff_two_sided_share,
        )
        violations = check_phase_corpus(corpus, min_count=args.count)
        if violations:
            for violation in violations[:20]:
                print("[ihlal] %s" % violation, file=sys.stderr)
            return 1
        RC.write_corpus(args.out, corpus)
        if args.positions_out:
            write_positions_file(args.positions_out, corpus["positions"])
        if not args.quiet:
            print("pozisyon=%d -> %s" % (len(corpus["positions"]), args.out))
            for phase in PHASES:
                print(
                    "  %-8s %6d  %6.2f%%  (hedef %6.2f%%)"
                    % (
                        phase,
                        corpus["histogram"][phase],
                        100.0 * corpus["actualShares"][phase],
                        100.0 * corpus["targetShares"].get(phase, 0.0),
                    )
                )
        return 0
    if args.command == "check":
        corpus = RC.read_corpus(args.corpus)
        violations = check_phase_corpus(corpus, tolerance=args.tolerance)
        if violations:
            for violation in violations[:20]:
                print("[ihlal] %s" % violation, file=sys.stderr)
            return 1
        print("OK: %d pozisyon" % len(corpus["positions"]))
        return 0
    if args.command == "plan":
        import gnubg_distill  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        plan = plan_reuse(
            dataset, count=args.count, seed=args.seed, keep_all=args.keep_all
        )
        positions = generate_missing_positions(
            plan,
            seed=args.seed,
            max_plies=args.max_plies,
            pool_factor=args.pool_factor,
            race_endgame_share=args.race_endgame_share,
            bearoff_two_sided_share=args.bearoff_two_sided_share,
        )
        plan["newPositions"] = len(positions)
        plan["newShares"] = phase_shares(positions)
        plan["newHistogram"] = phase_histogram(positions)
        plan["source"] = str(args.data)
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(plan, indent=2), encoding="utf-8")
        if args.positions_out:
            write_positions_file(args.positions_out, positions)
        if not args.quiet:
            print("plan -> %s" % args.out)
            print(
                "  %-8s %8s %8s %8s %8s"
                % ("faz", "hedef", "mevcut", "kullan", "yeni")
            )
            for phase in PHASES:
                print(
                    "  %-8s %8d %8d %8d %8d"
                    % (
                        phase,
                        plan["quotas"].get(phase, 0),
                        plan["available"].get(phase, 0),
                        plan["reuse"].get(phase, 0),
                        plan["new"].get(phase, 0),
                    )
                )
            print("  yeni etiketlenecek: %d" % len(positions))
        return 0
    if args.command == "combine":
        import gnubg_distill  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        plan = json.loads(args.plan.read_text(encoding="utf-8"))
        new_dataset = (
            gnubg_distill.load_policy_dataset(args.new) if args.new else None
        )
        combined = combine_reuse(
            dataset,
            plan,
            new_dataset,
            meta={
                "phaseBalanced": True,
                "phasePlan": str(args.plan),
                "phaseSource": str(args.data),
                "phaseNew": str(args.new) if args.new else None,
            },
        )
        gnubg_distill.save_policy_dataset(combined, args.out)
        if not args.quiet:
            print(
                "birlesti: %d pozisyon, %d aday -> %s"
                % (len(combined), combined.x.shape[0], args.out)
            )
        return 0
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
