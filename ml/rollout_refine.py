"""F8-05: kesik (truncated) rollout ile **3T deger hedefi** uretimi - B2.

Neden. Faz 8 M5/A3 kararlarin **kademeli gerceklikle** cozulmesini ister:
3P cozum -> 0,05 equity yakinsa 3T -> 0,02 yakinsamada tam rollout. Bu modul
**3T** basamagini kurar: pozisyondan itibaren ``truncate_plies`` yarim hamle
oynanir (hamle secimi agin deger kafasiyla), yaprakta agin degeri ya da kesin
terminal degeri kullanilir. Boylece 2-ply gnubg ``eval``'inden guclu, tam
rollout'tan cok daha ucuz bir referans elde edilir.

Neden gnubg rollout degil. ``ml/gnubg_rollout.py`` olctu: bu gnubg derlemesi
(1.08.003-mingw) ``rollout`` komutunu calistirir ama equity **basmez**; Python
API'sinde rollout fonksiyonu yoktur. 3T referansi kendi motorumuzla uretilmek
zorunda.

Varyans indirgeme (uc bagimsiz mekanizma)
-----------------------------------------
1. **Tabakalama.** Her yarim hamle icin 21 zarin her biri tam olarak
   ``trials // 21`` kez gecer; ilk zarin ortalamasinin ornekleme varyansi
   sifirdir.
2. **Ortak rastgele sayilar (CRN).** Ayni pozisyondaki **tum adaylar ayni zar
   dizilerini** gorur (``refine_candidates``). Hamle secimi farklara baktigi
   icin bu, karar gurultusunu buyuk olcude siler.

Antitetik cift **varsayilan olarak kapalidir** ve olcumle reddedildi. Duz
ornekleme, tabakalama ve tabakalama+antitetik, baslangic pozisyonunda sahte
skorerle olculdu (``variance_report``, ``efficiency = 1/(varyans*n)``)::

    plies=1  trials=210  duz 423,98 | tabakali 450,08 (1,06x) | +antitetik 225,04 (0,53x)
    plies=2  trials=63   duz  1,00x | tabakali 0,98x          | +antitetik 0,42x
    plies=3  trials=63   duz  1,00x | tabakali 1,19x          | +antitetik 0,61x

Sebep: yaprak degeri verildiginde tek rastgelelik zar dizisidir ve ``7 - d``
**baska bir hamle** secer; getiri zarda antisimetrik degildir, dolayisiyla
ciftler birbirini goturmez. Dizi sayisi ikiye katlandigi icin birim maliyet
basina bilgi **duser**. ``antithetic=True`` yalnizca deney icin birakildi.

Determinizm. Diziler yalnizca ``(trials, length, seed, stratify, antithetic)``
fonksiyonudur ve is parcacigi sayisindan **bagimsizdir**. Toplama sabit sirada
yapilir; ``workers`` degistiginde sonuc bit-bazinda aynidir.

Kullanim::

    python ml/rollout_refine.py variance --model ml/runs/.../model.onnx \
        --positions ml/artifacts/search1_corpus.json --trials 1296
    python ml/rollout_refine.py targets --model ... --positions ... --out ...
"""

from __future__ import annotations

import argparse
import json
import math
import random
import statistics
import sys
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Callable, Sequence

ML_DIR = Path(__file__).resolve().parent
REPO_ROOT = ML_DIR.parent
for _p in (str(ML_DIR), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gnubg_er  # noqa: E402
from er_paths import DICE_ROLLS, terminal_equity  # noqa: E402
from tools import reference_gen as refgen  # noqa: E402

ROLLOUT_VERSION = 1

#: M5'in istedigi tam rollout yolu sayisi (3T icin ust sinir).
DEFAULT_TRIALS = 1296

#: 3T: yaprakta 3 yarim hamle oynanir.
DEFAULT_TRUNCATE_PLIES = 3

#: Sabit tohum (kosular arasi karsilastirma icin).
DEFAULT_SEED = 20261128

#: 21 zarin tam bir tabaka olusturdugu en kucuk deneme sayisi.
STRATUM_SIZE = len(DICE_ROLLS)

#: Yaprak degeri: ``(board, white_off, black_off, turn) -> equity``.
LeafValue = Callable[[Sequence[int], int, int, int], float]


class RolloutError(RuntimeError):
    """Rollout parametreleri ya da girdisi gecersiz."""


# ----------------------------------------------------------------------
# Zar dizileri
# ----------------------------------------------------------------------


def _complement(roll: tuple[int, int]) -> tuple[int, int]:
    """Zarin tamamlayicisi (``7 - d``), kucuk zar once olacak sekilde."""
    a, b = 7 - roll[0], 7 - roll[1]
    return (a, b) if a <= b else (b, a)


def _stratified_rolls(rng: random.Random, count: int) -> list[tuple[int, int]]:
    """``count`` zar; her 21'lik blokta her zar tam bir kez."""
    out: list[tuple[int, int]] = []
    while len(out) < count:
        block = list(DICE_ROLLS)
        rng.shuffle(block)
        out.extend(block)
    return out[:count]


def dice_sequences(
    trials: int,
    length: int,
    seed: int = DEFAULT_SEED,
    *,
    stratify: bool = True,
    antithetic: bool = False,
) -> list[tuple[tuple[int, int], ...]]:
    """``trials`` adet ``length`` uzunlugunda zar dizisi (deterministik).

    Tabakalama **her yarim hamle icin ayri** uygulanir: her pozisyonda 21 zarin
    her biri esit sayida gecer. ``antithetic`` iken her dizi icin tamamlayici
    dizi de eklenir, yani donen liste ``2 * trials`` elemanlidir.
    """
    if trials < 1:
        raise RolloutError("trials pozitif olmali: %r" % (trials,))
    if length < 1:
        raise RolloutError("length pozitif olmali: %r" % (length,))

    rng = random.Random(int(seed))
    columns: list[list[tuple[int, int]]] = []
    for _ in range(length):
        if stratify:
            columns.append(_stratified_rolls(rng, trials))
        else:
            columns.append([rng.choice(DICE_ROLLS) for _ in range(trials)])

    sequences = [tuple(columns[k][i] for k in range(length)) for i in range(trials)]
    if antithetic:
        # Once tamamlayicilar uretilir: extend'e verilen uretec ayni listeyi
        # dolasirsa liste sonsuza kadar buyur.
        mirrors = [tuple(_complement(roll) for roll in seq) for seq in sequences]
        sequences.extend(mirrors)
    return sequences


# ----------------------------------------------------------------------
# Tek dizi oynanisi
# ----------------------------------------------------------------------


def _dice_list(roll: tuple[int, int]) -> list[int]:
    d1, d2 = roll
    return [d1, d1, d1, d1] if d1 == d2 else [d1, d2]


def _net_leaf(scorer: Any, tempo: float = 0.0) -> LeafValue:
    """Varsayilan yaprak degeri: agin deger kafasi (oyuncunun bakisindan).

    ``tempo`` (F8-12) **sira avantaji** duzeltmesidir. Deger kafasi
    afterstate'ler uzerinde egitilir; orada vektoru veren oyuncu **sirada
    degildir**. Yaprakta ise ag "sirada olan oyuncunun" degeri icin
    sorgulanir; ag bu iki durumu ayirt edemez (HigginsNet antisimetrik
    oldugu icin bakis cevirmek de ise yaramaz). Sonuc, tek/cift ply'e gore
    isaret degistiren sistematik bir sapmadir: 3-ply deger gnubg 2-ply'den
    ~0,22 dusuk cikar. ``tempo`` bu sapmayi kapatir; ``estimate_tempo`` ile
    olculur.
    """

    def leaf(board: Sequence[int], white_off: int, black_off: int, turn: int) -> float:
        vector = gnubg_er.vectorize(board, white_off, black_off, perspective=turn)
        return float(scorer.values([vector])[0]) + float(tempo)

    return leaf


def play_sequence(
    scorer: Any,
    board: Sequence[int],
    turn: int,
    white_off: int,
    black_off: int,
    sequence: Sequence[tuple[int, int]],
    *,
    leaf_value: LeafValue | None = None,
    tempo: float = 0.0,
) -> tuple[float, bool]:
    """Tek zar dizisini oynar; ``(kok_bakisindan_deger, terminal_mi)``.

    Hamle secimi agin deger kafasinin argmax'idir. Rakip oynayamiyorsa (bar
    kapali) sira atlanir. Yaprakta once kesin terminal degeri denenir; oyun
    bitmemisse ``leaf_value`` (varsayilan: agin deger kafasi) kullanilir.
    """
    leaf = leaf_value or _net_leaf(scorer, tempo)
    cur_turn = int(turn)
    sign = 1.0
    cur_board = list(board)
    wo, bo = int(white_off), int(black_off)

    for roll in sequence:
        exact = terminal_equity(cur_board, wo, bo, cur_turn)
        if exact is not None:
            return sign * exact, True
        max_steps, states = refgen.legal_after_states(
            cur_board, cur_turn, _dice_list(roll), wo, bo
        )
        if max_steps == 0 or not states:
            cur_turn = -cur_turn
            sign = -sign
            continue
        ordered = sorted(states)
        vectors = [
            gnubg_er.vectorize(b, w, k, perspective=cur_turn) for (b, w, k) in ordered
        ]
        values = scorer.values(vectors)
        best = max(range(len(values)), key=lambda i: values[i])
        cur_board = list(ordered[best][0])
        wo, bo = int(ordered[best][1]), int(ordered[best][2])
        cur_turn = -cur_turn
        sign = -sign

    exact = terminal_equity(cur_board, wo, bo, cur_turn)
    if exact is not None:
        return sign * exact, True
    return sign * float(leaf(cur_board, wo, bo, cur_turn)), False



# ----------------------------------------------------------------------
# Kilitli adimda (batched) oynanis - F8-09
# ----------------------------------------------------------------------


def play_sequences_batched(
    scorer: Any,
    board: Sequence[int],
    turn: int,
    white_off: int,
    black_off: int,
    sequences: Sequence[Sequence[tuple[int, int]]],
    *,
    leaf_value: LeafValue | None = None,
    tempo: float = 0.0,
) -> list[tuple[float, bool]]:
    """``play_sequence`` ile **ayni** sonucu veren, ama skoreri partileyen surum.

    Tum diziler kilitli adimda oynatilir: her yarim hamlede butun aktif
    denemelerin aday vektorleri **tek** skorer cagrisinda degerlendirilir.
    Skorer cagri sayisi ``trials * plies`` yerine ``plies`` olur; sonuc
    bit-bazinda aynidir cunku ag her vektoru bagimsiz degerlendirir ve
    argmax ayni aday kumesi uzerinde alinir.

    Donen liste girdi sirasindadir: ``(kok_bakisindan_deger, terminal_mi)``.
    """
    count = len(sequences)
    if count == 0:
        return []
    length = max(len(seq) for seq in sequences)

    cur_board = [list(board) for _ in range(count)]
    cur_turn = [int(turn)] * count
    wo = [int(white_off)] * count
    bo = [int(black_off)] * count
    sign = [1.0] * count
    done = [False] * count
    value = [0.0] * count
    terminal = [False] * count

    for ply in range(length):
        active = [i for i in range(count) if not done[i]]
        if not active:
            break

        # 1) Terminal kontrolu (skorer cagrisi yok).
        pending: list[int] = []
        for i in active:
            exact = terminal_equity(cur_board[i], wo[i], bo[i], cur_turn[i])
            if exact is not None:
                value[i] = sign[i] * exact
                terminal[i] = True
                done[i] = True
            else:
                pending.append(i)

        # 2) Her deneme icin aday listesi; oynayamayan sirayi cevirir.
        vectors: list[Sequence[float]] = []
        spans: list[tuple[int, int, list[tuple[Any, int, int]]]] = []
        for i in pending:
            seq = sequences[i]
            if ply >= len(seq):
                # Dizi tukendi: yaprak asamasina birak.
                continue
            max_steps, states = refgen.legal_after_states(
                cur_board[i], cur_turn[i], _dice_list(seq[ply]), wo[i], bo[i]
            )
            if max_steps == 0 or not states:
                cur_turn[i] = -cur_turn[i]
                sign[i] = -sign[i]
                continue
            ordered = sorted(states)
            start = len(vectors)
            for (b, w, k) in ordered:
                vectors.append(
                    gnubg_er.vectorize(b, w, k, perspective=cur_turn[i])
                )
            spans.append((i, start, ordered))

        # 3) Tek skorer cagrisi.
        if vectors:
            scores = scorer.values(vectors)
            for (i, start, ordered) in spans:
                stop = start + len(ordered)
                chunk = scores[start:stop]
                best = max(range(len(chunk)), key=lambda j: chunk[j])
                b, w, k = ordered[best]
                cur_board[i] = list(b)
                wo[i] = int(w)
                bo[i] = int(k)
                cur_turn[i] = -cur_turn[i]
                sign[i] = -sign[i]

    # 4) Yaprak: terminal degilse leaf_value (varsayilan: agin deger kafasi).
    leaves = [i for i in range(count) if not done[i]]
    if leaves:
        if leaf_value is None:
            leaf_vectors = [
                gnubg_er.vectorize(
                    cur_board[i], wo[i], bo[i], perspective=cur_turn[i]
                )
                for i in leaves
            ]
            leaf_scores = scorer.values(leaf_vectors)
            for i, score in zip(leaves, leaf_scores):
                value[i] = sign[i] * (float(score) + float(tempo))
                terminal[i] = False
        else:
            for i in leaves:
                value[i] = sign[i] * float(
                    leaf_value(cur_board[i], wo[i], bo[i], cur_turn[i])
                )
                terminal[i] = False

    return [(value[i], terminal[i]) for i in range(count)]


# ----------------------------------------------------------------------
# Yapilandirma ve sonuc
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class RolloutConfig:
    """3T rollout ayarlari."""

    trials: int = DEFAULT_TRIALS
    truncate_plies: int = DEFAULT_TRUNCATE_PLIES
    seed: int = DEFAULT_SEED
    stratify: bool = True
    antithetic: bool = False
    workers: int = 1
    #: Tum dizileri **kilitli adimda** oynat ve skorer cagrilarini tek partide
    #: birlestir (F8-09). Sonuc bit-bazinda aynidir; skorer cagri sayisi
    #: ``trials`` yerine ``plies`` olur. ``False`` iken dizi-dizi (eski) yol.
    batched: bool = True
    #: Yaprak degerine eklenen **sira avantaji** duzeltmesi (F8-12). Deger
    #: kafasi "sirada olmayan oyuncunun" degeriyle egitildigi icin yaprakta
    #: sistematik bir ply-parite sapmasi olusur; ``estimate_tempo`` bunu
    #: olcer. ``0.0`` eski (sapmali) davranistir.
    tempo: float = 0.0

    def validate(self) -> None:
        if self.trials < 1:
            raise RolloutError("trials pozitif olmali: %r" % (self.trials,))
        if self.truncate_plies < 1:
            raise RolloutError(
                "truncate_plies pozitif olmali: %r" % (self.truncate_plies,)
            )
        if self.workers < 1:
            raise RolloutError("workers pozitif olmali: %r" % (self.workers,))

    def to_dict(self) -> dict[str, Any]:
        return {
            "trials": int(self.trials),
            "truncatePlies": int(self.truncate_plies),
            "seed": int(self.seed),
            "stratify": bool(self.stratify),
            "antithetic": bool(self.antithetic),
            "workers": int(self.workers),
            "batched": bool(self.batched),
            "tempo": round(float(self.tempo), 6),
        }


@dataclass
class RolloutResult:
    """Bir pozisyonun (ya da adayin) 3T rollout degeri."""

    value: float
    sequences: int
    std_error: float
    terminal_leaves: int
    truncated_leaves: int
    config: RolloutConfig = field(default_factory=RolloutConfig)

    def to_dict(self) -> dict[str, Any]:
        return {
            "value": round(self.value, 6),
            "sequences": int(self.sequences),
            "stdError": round(self.std_error, 6),
            "terminalLeaves": int(self.terminal_leaves),
            "truncatedLeaves": int(self.truncated_leaves),
            "config": self.config.to_dict(),
        }


def sequence_values(
    scorer: Any,
    board: Sequence[int],
    turn: int,
    white_off: int,
    black_off: int,
    config: RolloutConfig | None = None,
    *,
    leaf_value: LeafValue | None = None,
    sequences: Sequence[Sequence[tuple[int, int]]] | None = None,
) -> list[float]:
    """Her zar dizisinin degeri (kok bakisindan), **girdi sirasinda**.

    ``sequences`` verilirse yeniden uretilmez; CRN bu sayede kurulur.
    """
    cfg = config or RolloutConfig()
    cfg.validate()
    seqs = (
        list(sequences)
        if sequences is not None
        else dice_sequences(
            cfg.trials,
            cfg.truncate_plies,
            cfg.seed,
            stratify=cfg.stratify,
            antithetic=cfg.antithetic,
        )
    )
    if not seqs:
        raise RolloutError("zar dizisi yok")

    if cfg.batched:
        pairs = play_sequences_batched(
            scorer,
            board,
            turn,
            white_off,
            black_off,
            seqs,
            leaf_value=leaf_value,
            tempo=cfg.tempo,
        )
        return [p[0] for p in pairs]

    def run(seq: Sequence[tuple[int, int]]) -> float:
        return play_sequence(
            scorer,
            board,
            turn,
            white_off,
            black_off,
            seq,
            leaf_value=leaf_value,
            tempo=cfg.tempo,
        )[0]

    if cfg.workers > 1 and len(seqs) > 1:
        with ThreadPoolExecutor(max_workers=int(cfg.workers)) as pool:
            return list(pool.map(run, seqs))
    return [run(seq) for seq in seqs]


def _summarize(
    values: Sequence[float],
    terminal_flags: Sequence[bool],
    config: RolloutConfig,
) -> RolloutResult:
    count = len(values)
    mean = math.fsum(values) / float(count)
    stderr = statistics.pstdev(values) / math.sqrt(count) if count > 1 else 0.0
    return RolloutResult(
        value=mean,
        sequences=count,
        std_error=stderr,
        terminal_leaves=sum(1 for flag in terminal_flags if flag),
        truncated_leaves=sum(1 for flag in terminal_flags if not flag),
        config=config,
    )


def rollout_value(
    scorer: Any,
    board: Sequence[int],
    turn: int,
    white_off: int = 0,
    black_off: int = 0,
    config: RolloutConfig | None = None,
    *,
    leaf_value: LeafValue | None = None,
) -> RolloutResult:
    """Pozisyonun 3T rollout degeri (kok oyuncusunun bakisindan)."""
    cfg = config or RolloutConfig()
    cfg.validate()
    seqs = dice_sequences(
        cfg.trials,
        cfg.truncate_plies,
        cfg.seed,
        stratify=cfg.stratify,
        antithetic=cfg.antithetic,
    )
    if cfg.batched:
        pairs = play_sequences_batched(
            scorer,
            board,
            turn,
            white_off,
            black_off,
            seqs,
            leaf_value=leaf_value,
            tempo=cfg.tempo,
        )
        return _summarize([p[0] for p in pairs], [p[1] for p in pairs], cfg)

    leaf = leaf_value or _net_leaf(scorer)
    pairs = [
        play_sequence(scorer, board, turn, white_off, black_off, seq, leaf_value=leaf)
        for seq in seqs
    ]
    return _summarize([p[0] for p in pairs], [p[1] for p in pairs], cfg)


def refine_candidates(
    scorer: Any,
    case: dict[str, Any],
    config: RolloutConfig | None = None,
    *,
    leaf_value: LeafValue | None = None,
) -> list[RolloutResult]:
    """Bir vakadaki **tum adaylar** icin 3T degeri, ortak zar dizileriyle (CRN).

    Aday bir afterstate'tir; sira rakibindir. Kok oyuncusunun degeri
    ``-mean(rakip degerleri)`` olur.
    """
    cfg = config or RolloutConfig()
    cfg.validate()
    turn = int(case["turn"])
    seqs = dice_sequences(
        cfg.trials,
        cfg.truncate_plies,
        cfg.seed,
        stratify=cfg.stratify,
        antithetic=cfg.antithetic,
    )
    leaf = leaf_value or _net_leaf(scorer, cfg.tempo)
    out: list[RolloutResult] = []
    for after in case["afterStates"]:
        if cfg.batched:
            pairs = play_sequences_batched(
                scorer,
                after["board"],
                -turn,
                int(after.get("whiteOff", 0) or 0),
                int(after.get("blackOff", 0) or 0),
                seqs,
                leaf_value=leaf_value,
                tempo=cfg.tempo,
            )
        else:
            pairs = [
                play_sequence(
                    scorer,
                    after["board"],
                    -turn,
                    int(after.get("whiteOff", 0) or 0),
                    int(after.get("blackOff", 0) or 0),
                    seq,
                    leaf_value=leaf,
                )
                for seq in seqs
            ]
        summary = _summarize([p[0] for p in pairs], [p[1] for p in pairs], cfg)
        summary.value = -summary.value
        out.append(summary)
    return out


def estimate_tempo(
    scorer: Any,
    cases: Sequence[dict[str, Any]],
    *,
    trials: int = 64,
    seed: int = DEFAULT_SEED,
) -> dict[str, Any]:
    """Yaprak **sira avantaji** sapmasini olcer (F8-12).

    Ayni adaylar 2 ve 3 ply ile oynatilir. Yaprakta sirada olan oyuncu
    ply-paritesine gore degistigi icin sapma isaret degistirir; farkin
    yarisi dogrudan ``tempo`` kestirimidir::

        tempo = (mean(T2) - mean(T3)) / 2

    Donen sozluk ``tempo`` ile birlikte ham ortalamalari ve ornek sayisini
    da verir (rapor icin).
    """
    if not cases:
        raise RolloutError("tempo kestirimi icin vaka gerekli")
    even: list[float] = []
    odd: list[float] = []
    for case in cases:
        turn = int(case["turn"])
        for after in case["afterStates"]:
            w = int(after.get("whiteOff", 0) or 0)
            k = int(after.get("blackOff", 0) or 0)
            for plies, bucket in ((2, even), (3, odd)):
                cfg = RolloutConfig(
                    trials=int(trials), truncate_plies=plies, seed=int(seed)
                )
                res = rollout_value(scorer, after["board"], -turn, w, k, cfg)
                bucket.append(-res.value)
    mean_even = math.fsum(even) / len(even)
    mean_odd = math.fsum(odd) / len(odd)
    return {
        "tempo": (mean_even - mean_odd) / 2.0,
        "meanEven": mean_even,
        "meanOdd": mean_odd,
        "samples": len(even),
        "trials": int(trials),
        "seed": int(seed),
    }


# ----------------------------------------------------------------------
# Varyans indirgeme olcumu
# ----------------------------------------------------------------------


def _efficiency(values: Sequence[float]) -> float:
    """Birim maliyet basina bilgi: ``1 / (varyans * dizi_sayisi)``."""
    if len(values) < 2:
        return 0.0
    variance = statistics.pvariance(values)
    if variance <= 0.0:
        return float("inf")
    return 1.0 / (variance * len(values))


def variance_report(
    scorer: Any,
    board: Sequence[int],
    turn: int,
    white_off: int = 0,
    black_off: int = 0,
    *,
    trials: int = 252,
    truncate_plies: int = DEFAULT_TRUNCATE_PLIES,
    seed: int = DEFAULT_SEED,
    leaf_value: LeafValue | None = None,
) -> dict[str, Any]:
    """Duz / tabakali / tabakali+antitetik varyansini karsilastirir.

    ``efficiency`` birim dizi maliyeti basina bilgidir; ``reduction`` duz
    orneklemeye gore kazanc carpanidir (1,0 = kazanc yok).
    """
    variants = {
        "plain": (False, False),
        "stratified": (True, False),
        "stratified+antithetic": (True, True),
    }
    rows: dict[str, Any] = {}
    base_eff = 0.0
    for name, (stratify, antithetic) in variants.items():
        cfg = RolloutConfig(
            trials=int(trials),
            truncate_plies=int(truncate_plies),
            seed=int(seed),
            stratify=stratify,
            antithetic=antithetic,
        )
        values = sequence_values(
            scorer, board, turn, white_off, black_off, cfg, leaf_value=leaf_value
        )
        eff = _efficiency(values)
        if name == "plain":
            base_eff = eff
        rows[name] = {
            "sequences": len(values),
            "mean": round(math.fsum(values) / len(values), 6),
            "std": round(statistics.pstdev(values), 6) if len(values) > 1 else 0.0,
            "efficiency": None if math.isinf(eff) else round(eff, 6),
            "reduction": None,
        }
    for name, row in rows.items():
        eff = row["efficiency"]
        if eff is None or base_eff in (0.0, float("inf")):
            row["reduction"] = None
        else:
            row["reduction"] = round(eff / base_eff, 4)
    return {
        "rolloutVersion": ROLLOUT_VERSION,
        "trials": int(trials),
        "truncatePlies": int(truncate_plies),
        "seed": int(seed),
        "variants": rows,
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def _load_cases(path: Path, limit: int | None) -> list[dict[str, Any]]:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = data.get("cases", data) if isinstance(data, dict) else data
    if not isinstance(cases, list):
        raise RolloutError("pozisyon dosyasi liste ya da {'cases': [...]} olmali")
    return cases[: int(limit)] if limit else cases


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="rollout_refine",
        description="3T kesik rollout deger hedefi - Faz 8 B2",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--model", required=True)
    common.add_argument("--positions", required=True)
    common.add_argument("--trials", type=int, default=DEFAULT_TRIALS)
    common.add_argument("--truncate-plies", type=int, default=DEFAULT_TRUNCATE_PLIES)
    common.add_argument("--seed", type=int, default=DEFAULT_SEED)
    common.add_argument("--workers", type=int, default=1)
    common.add_argument("--limit", type=int, default=None)
    common.add_argument("--out", default=None)

    sub.add_parser("targets", parents=[common], help="3T deger hedefleri uret")
    sub.add_parser("variance", parents=[common], help="varyans indirgeme olcumu")
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    scorer = gnubg_er.OnnxScorer(Path(args.model))
    cases = _load_cases(Path(args.positions), args.limit)
    cfg = RolloutConfig(
        trials=int(args.trials),
        truncate_plies=int(args.truncate_plies),
        seed=int(args.seed),
        workers=int(args.workers),
    )
    if args.command == "variance":
        if not cases:
            print("pozisyon yok", file=sys.stderr)
            return 2
        case = cases[0]
        report = variance_report(
            scorer,
            case["board"],
            int(case["turn"]),
            int(case.get("whiteOff", 0) or 0),
            int(case.get("blackOff", 0) or 0),
            trials=int(args.trials),
            truncate_plies=int(args.truncate_plies),
            seed=int(args.seed),
        )
        text = json.dumps(report, ensure_ascii=False, indent=2)
        if args.out:
            Path(args.out).write_text(text + "\n", encoding="utf-8")
        print(text)
        return 0

    rows = []
    for case in cases:
        results = refine_candidates(scorer, case, cfg)
        best = max(range(len(results)), key=lambda i: results[i].value)
        rows.append(
            {
                "name": case.get("name"),
                "turn": int(case["turn"]),
                "best": best,
                "candidates": [r.to_dict() for r in results],
            }
        )
    payload = {
        "rolloutVersion": ROLLOUT_VERSION,
        "config": cfg.to_dict(),
        "positions": len(rows),
        "rows": rows,
    }
    text = json.dumps(payload, ensure_ascii=False, indent=2)
    if args.out:
        Path(args.out).write_text(text + "\n", encoding="utf-8")
    print("pozisyon=%d trials=%d" % (len(rows), cfg.trials))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
