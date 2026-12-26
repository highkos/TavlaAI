"""F8-15 -- faz uzmanlari (phase experts).

``large`` taban agi tek bir agdir. 100K korpusunda **aday afterstate**'lerinin
neredeyse tamami temas fazindadir; yaris fazi yapisal olarak eksiktir
(F8-15.1: pozisyon bazinda contact %64,8 / bar %32,9 / bearoff %1,4 /
race %0,8). Bu modul aday afterstate'lerini fazina gore ayirir, boylece her
faz icin ayri bir uzman ag egitilebilir.

Neden **afterstate** fazi (hamle oncesi pozisyon fazi degil): agin
degerlendirdigi sey afterstate'tir, dolayisiyla yonlendirme de aday basina
yapilir. Bu secim bar pozisyonlarini sorunsuz kilar -- bar pozisyonunun
afterstate'leri temastir ve temas uzmani tarafindan degerlendirilir; hamle
oncesi faza gore bolmek bu pozisyonlari hicbir gruba dogru sekilde
yerlestiremezdi.

Faz tanimi perspektiften **bagimsizdir**: ``er_harness.classify_phase`` renk
takasi altinda simetriktir (bar/bearoff/closed/race/contact kosullarinin
hepsi ayni anda takas olur). Bu yuzden korpusta ``turn`` alani olmasa da
``phases_of_vectors(x, 1)`` dogru etiketi verir.

Toplu (batch) faz hesabi ``phase_split.phase_of_vector``'in hizli yoludur;
``test_phase_experts.py`` ikisinin **birebir** ayni sonucu verdigini kilitler.
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any, Sequence

import numpy as np

import gnubg_er
import phase_split
import race_corpus

PHASE_EXPERTS_VERSION = 1

#: Uzman adlari (``phase_split.GROUPS`` ile ayni sira).
EXPERTS = phase_split.GROUPS

#: ``gnubg_er`` vektor yerlesimi (``phase_split`` ile ayni).
ACTIVE_OFFSET = phase_split.ACTIVE_OFFSET
OPP_OFFSET = phase_split.OPP_OFFSET
ACTIVE_BAR = phase_split.ACTIVE_BAR
OPP_BAR = phase_split.OPP_BAR
ACTIVE_OFF = phase_split.ACTIVE_OFF
OPP_OFF = phase_split.OPP_OFF
BAR_SCALE = phase_split.BAR_SCALE
OFF_SCALE = phase_split.OFF_SCALE

#: Toplu hesapta tek seferde islenen aday sayisi (bellek tavani).
DEFAULT_CHUNK = 200_000

#: Erken durma istenen adimlarin bu oranindan once tetiklenirse uyari verilir.
#: F8-21: F8-17/18/19/20 kosularinin bir bolumu sessizce yarida kesildi ve
#: verdiktler yakinsamamis modeller uzerinden verildi.
EARLY_STOP_WARN_RATIO = 0.5


class PhaseExpertError(ValueError):
    """Faz uzmani girdisi gecersiz."""


# ----------------------------------------------------------------------
# Toplu vektor cozumu
# ----------------------------------------------------------------------


def _counts_from_slots(slots: np.ndarray) -> np.ndarray:
    """``[M, 24, 4]`` slot blogundan ``[M, 24]`` tas sayisi (``_slot_count`` vektorel)."""
    s0 = slots[..., 0]
    s1 = slots[..., 1]
    s2 = slots[..., 2]
    s3 = slots[..., 3]
    counts = np.where(
        s2 >= 0.5,
        3.0 + np.rint(s3 * BAR_SCALE),
        np.where(s1 >= 0.5, 2.0, np.where(s0 >= 0.5, 1.0, 0.0)),
    )
    return counts.astype(np.int16)


def devectorize_batch(
    block: np.ndarray, perspective: int = 1
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """``[M, 221]`` blogunu ``(boards [M, 26], white_off [M], black_off [M])`` yapar.

    ``boards`` mutlak Beyaz cercevesindedir (``boards[:, 0]`` = Beyaz bar,
    ``boards[:, 25]`` = Siyah bar, pozitif = Beyaz). ``phase_split.devectorize``
    ile ayni sozlesme; burada yalnizca toplu calisir.
    """
    block = np.asarray(block, dtype=np.float32)
    if block.ndim != 2 or int(block.shape[1]) != gnubg_er.VECTOR_SIZE:
        raise PhaseExpertError(
            "blok [M, %d] olmali, %r geldi" % (gnubg_er.VECTOR_SIZE, block.shape)
        )
    if perspective not in (1, -1):
        raise PhaseExpertError("perspective +1 veya -1 olmali: %r" % (perspective,))

    m = int(block.shape[0])
    active = _counts_from_slots(
        block[:, ACTIVE_OFFSET : ACTIVE_OFFSET + 96].reshape(m, 24, 4)
    )
    opp = _counts_from_slots(block[:, OPP_OFFSET : OPP_OFFSET + 96].reshape(m, 24, 4))

    active_bar = np.rint(block[:, ACTIVE_BAR] * BAR_SCALE).astype(np.int16)
    opp_bar = np.rint(block[:, OPP_BAR] * BAR_SCALE).astype(np.int16)
    active_off = np.rint(block[:, ACTIVE_OFF] * OFF_SCALE).astype(np.int16)
    opp_off = np.rint(block[:, OPP_OFF] * OFF_SCALE).astype(np.int16)

    if perspective > 0:
        white, black = active[:, ::-1], opp[:, ::-1]
        white_bar, black_bar = active_bar, opp_bar
        white_off, black_off = active_off, opp_off
    else:
        white, black = opp, active
        white_bar, black_bar = opp_bar, active_bar
        white_off, black_off = opp_off, active_off

    boards = np.zeros((m, 26), dtype=np.int16)
    boards[:, 1:25] = white.astype(np.int16) - black.astype(np.int16)
    boards[:, 0] = white_bar
    boards[:, 25] = -black_bar
    return boards, white_off, black_off


def phases_of_boards(boards: np.ndarray) -> np.ndarray:
    """``[M, 26]`` tahtalarin fazlari (``classify_phase`` tanimi, turn = +1).

    Faz perspektiften bagimsiz oldugu icin tek dal yeterlidir; ``turn = -1``
    icin dogru sonucu vermek uzere tahta zaten aynalanmis olarak gelir.
    """
    boards = np.asarray(boards)
    if boards.ndim != 2 or int(boards.shape[1]) != 26:
        raise PhaseExpertError("tahta blogu [M, 26] olmali, %r geldi" % (boards.shape,))

    white = boards[:, 1:25]
    black = -boards[:, 1:25]
    bar = (boards[:, 0] > 0) | (boards[:, 25] < 0)
    # ``is_bear_off_mode(board, 1)``: bar yok ve 1..18'de **Beyaz** tasi yok.
    # Toplam kullanilamaz -- pozitif ve negatif taslar birbirini goturur.
    bearoff = (boards[:, 0] == 0) & ~(white[:, 0:18] > 0).any(axis=1)
    closed = (black[:, 0:6] >= 2).all(axis=1)

    points = np.arange(1, 25)
    has_white = white > 0
    has_black = black > 0
    min_white = np.where(
        has_white.any(axis=1), points[np.argmax(has_white, axis=1)], 25
    )
    max_black = np.where(
        has_black.any(axis=1), points[23 - np.argmax(has_black[:, ::-1], axis=1)], 0
    )
    race = min_white >= max_black

    out = np.full(int(boards.shape[0]), "contact", dtype=object)
    out[race] = "race"
    out[closed] = "closed"
    out[bearoff] = "bearoff"
    out[bar] = "bar"
    return out


def phases_of_vectors(
    block: np.ndarray, perspective: int = 1, *, chunk: int = DEFAULT_CHUNK
) -> np.ndarray:
    """``[M, 221]`` blogunun faz etiketleri (parcali, bellek dostu)."""
    block = np.asarray(block, dtype=np.float32)
    if block.ndim != 2:
        raise PhaseExpertError("blok 2 boyutlu olmali: %r" % (block.shape,))
    if chunk <= 0:
        raise PhaseExpertError("chunk pozitif olmali: %r" % (chunk,))
    total = int(block.shape[0])
    out = np.empty(total, dtype=object)
    for start in range(0, total, chunk):
        stop = min(start + chunk, total)
        boards, _, _ = devectorize_batch(block[start:stop], perspective)
        out[start:stop] = phases_of_boards(boards)
    return out


# ----------------------------------------------------------------------
# Veri kumesi islemleri
# ----------------------------------------------------------------------


def candidate_masks(phases: Sequence[str]) -> dict[str, np.ndarray]:
    """Aday bazli grup maskeleri (``phase_split.group_masks`` sarmalayicisi)."""
    return phase_split.group_masks(phases)


def subset_candidates(dataset, mask: np.ndarray):
    """Yalnizca ``mask``'teki **adaylari** tutan yeni bir ``PolicyDataset`` kurar.

    En iyi adayi maskeye takilan pozisyon **tamamen** dusurulur: en iyi aday
    olmadan pozitif etiket yoktur ve ``best`` indeksi sessizce kaydirilamaz.
    """
    mask = np.asarray(mask, dtype=bool)
    if mask.ndim != 1 or int(mask.shape[0]) != int(dataset.x.shape[0]):
        raise PhaseExpertError(
            "maske [%d] olmali, %r geldi" % (int(dataset.x.shape[0]), mask.shape)
        )

    offsets = np.asarray(dataset.offsets, dtype=np.int64)
    keep_positions: list[int] = []
    keep_candidates: list[np.ndarray] = []
    new_best: list[int] = []
    for i in range(len(dataset)):
        start = int(offsets[i])
        stop = int(offsets[i + 1])
        local = mask[start:stop]
        if not local.any():
            continue
        idx = np.flatnonzero(local)
        best = int(dataset.best[i])
        slot = int(np.searchsorted(idx, best))
        if slot >= idx.size or int(idx[slot]) != best:
            continue
        keep_positions.append(i)
        keep_candidates.append(idx + start)
        new_best.append(slot)

    if not keep_positions:
        raise PhaseExpertError("maske hicbir pozisyonu tam birakmadi")

    take = np.concatenate(keep_candidates)
    pos = np.asarray(keep_positions, dtype=np.int64)
    counts = np.asarray([len(c) for c in keep_candidates], dtype=np.int64)
    new_offsets = np.zeros(len(pos) + 1, dtype=np.int64)
    np.cumsum(counts, out=new_offsets[1:])

    import gnubg_distill  # noqa: PLC0415

    return gnubg_distill.PolicyDataset(
        x=np.asarray(dataset.x[take], dtype=np.float32),
        offsets=new_offsets,
        best=np.asarray(new_best, dtype=np.int32),
        y=np.asarray(dataset.y[pos], dtype=np.float32),
        meta=dict(dataset.meta),
        dist=(
            np.asarray(dataset.dist[pos], dtype=np.float32)
            if dataset.has_dist()
            else None
        ),
        cand_equity=(
            np.asarray(dataset.cand_equity[take], dtype=np.float32)
            if dataset.has_cand_equity()
            else None
        ),
        cand_3t=(
            np.asarray(dataset.cand_3t[take], dtype=np.float32)
            if dataset.has_cand_3t()
            else None
        ),
    )


def empty_dataset(dataset):
    """Ayni semaya sahip **bos** bir ``PolicyDataset`` uretir."""
    import gnubg_distill  # noqa: PLC0415

    return gnubg_distill.PolicyDataset(
        x=np.zeros((0, int(dataset.x.shape[1])), dtype=np.float32),
        offsets=np.zeros(1, dtype=np.int64),
        best=np.zeros(0, dtype=np.int32),
        y=np.zeros(0, dtype=np.float32),
        meta=dict(dataset.meta),
        dist=None,
        cand_equity=(
            np.zeros(0, dtype=np.float32) if dataset.has_cand_equity() else None
        ),
        cand_3t=np.zeros(0, dtype=np.float32) if dataset.has_cand_3t() else None,
    )


def split_candidates(dataset, *, chunk: int = DEFAULT_CHUNK) -> dict[str, Any]:
    """Veri kumesini aday fazina gore uzmanlara boler.

    Bos kalan grup **bos veri kumesi** olarak doner (hata degil): kucuk
    korpuslarda yaris/bearoff grubu dogal olarak bos olabilir ve bu durum
    cagiranin karari olmalidir.
    """
    phases = phases_of_vectors(dataset.x, 1, chunk=chunk)
    masks = candidate_masks(phases)
    parts: dict[str, Any] = {}
    for group in EXPERTS:
        mask = masks[group]
        parts[group] = (
            subset_candidates(dataset, mask) if bool(mask.any()) else empty_dataset(dataset)
        )
    return parts


def phase_stats(dataset, *, chunk: int = DEFAULT_CHUNK) -> dict[str, Any]:
    """Aday ve pozisyon bazli faz dagilimi."""
    phases = phases_of_vectors(dataset.x, 1, chunk=chunk)
    offsets = np.asarray(dataset.offsets, dtype=np.int64)
    best_phases = phases[offsets[:-1] + np.asarray(dataset.best, dtype=np.int64)]
    return {
        "positions": int(len(dataset)),
        "candidates": int(dataset.x.shape[0]),
        "candidatePhases": phase_split.phase_histogram(phases),
        "candidateGroups": phase_split.group_histogram(phases),
        "positionPhases": phase_split.phase_histogram(best_phases),
        "positionGroups": phase_split.group_histogram(best_phases),
    }


def prepare_splits(
    dataset,
    *,
    val_fraction: float = 0.1,
    seed: int = 0,
    extra_race=None,
    chunk: int = DEFAULT_CHUNK,
) -> dict[str, Any]:
    """Global egitim/dogrulama ayrimi + grup bazli bolumleme.

    Ayirma **pozisyon** duzeyinde ve tek seferde yapilir; boylece bir
    pozisyonun adaylari iki tarafa birden dusmez. Kontrol kosusu (tum
    korpus) ile uzman kosulari ayni egitim kumesini gorur, yalnizca faz
    filtresi farklidir -- karsilastirma bu yuzden temizdir.

    ``extra_race`` verilirse yaris grubunun **egitim** tarafina eklenir;
    dogrulama tarafi 100K korpusundan gelir (sizinti olmaz). Ayni veri
    ``trainAll``'a da eklenir, cunku ``trainAll`` grup egitim kumelerinin
    birlesimidir ve kontrol kosusu da bu veriyi gormelidir (F8-15.13).
    """
    import gnubg_distill  # noqa: PLC0415

    n = len(dataset)
    if n == 0:
        raise PhaseExpertError("veri kumesi bos")
    n_val = int(round(n * val_fraction)) if val_fraction > 0 else 0
    if n_val >= n:
        raise PhaseExpertError("val_fraction tum veri kumesini ayiriyor")
    perm = np.random.default_rng(seed).permutation(n)
    val_idx = np.sort(perm[:n_val]) if n_val else np.zeros(0, dtype=np.int64)
    train_idx = np.sort(perm[n_val:]) if n_val else np.arange(n)

    train_all = dataset.subset(train_idx)
    val_all = dataset.subset(val_idx) if n_val else empty_dataset(dataset)
    parts_train = split_candidates(train_all, chunk=chunk)
    parts_val = split_candidates(val_all, chunk=chunk) if n_val else {
        group: empty_dataset(dataset) for group in EXPERTS
    }
    if extra_race is not None and len(extra_race) > 0:
        parts_train["race"] = gnubg_distill.concat_policy_datasets(
            [parts_train["race"], extra_race], meta={"extraRace": True}
        )
        # ``trainAll`` grup egitim kumelerinin birlesimi olmak zorundadir;
        # ek yaris verisi yalnizca yaris grubuna eklenirse bu degismez bozulur
        # ve kontrol kosusu ayni veriyi gormez (F8-15.13).
        train_all = gnubg_distill.concat_policy_datasets(
            [train_all, extra_race], meta={"extraRace": True}
        )
    return {
        "trainAll": train_all,
        "valAll": val_all,
        "train": parts_train,
        "val": parts_val,
    }


def split_dataset(dataset, *, val_fraction: float = 0.2, seed: int = 0):
    """Pozisyon duzeyinde egitim/dogrulama ayrimi; ``(train, val)`` dondurur.

    ``prepare_splits`` ile ayni permutasyon formulunu kullanir, boylece ayni
    tohum ayni ayrimi verir. Kucuk korpuslarda (yaris korpusu gibi) dogrulama
    kumesini buyutmek icin kullanilir.
    """
    n = len(dataset)
    if n == 0:
        raise PhaseExpertError("veri kumesi bos")
    n_val = int(round(n * val_fraction)) if val_fraction > 0 else 0
    if n_val >= n:
        raise PhaseExpertError("val_fraction tum veri kumesini ayiriyor")
    perm = np.random.default_rng(seed).permutation(n)
    train_idx = np.sort(perm[n_val:])
    train = dataset.subset(train_idx)
    # ``subset([])`` bos dizileri birlestirmeye calisip hata verir; bos
    # taraf ``empty_dataset`` ile uretilir (F8-15.9).
    val = empty_dataset(dataset) if n_val == 0 else dataset.subset(np.sort(perm[:n_val]))
    return train, val


# ----------------------------------------------------------------------
# Yaris korpusu -> PolicyDataset
# ----------------------------------------------------------------------


def race_corpus_dataset(corpus: dict, *, context: str = "money"):
    """``race_corpus`` JSON'unu ``PolicyDataset``'e cevirir.

    Aday vektorleri **hamle yapanin** perspektifiyle uretilir (``turn``);
    ``cand_equity`` etiketsiz adaylar icin ``nan`` olur ve egitimde maskelenir.
    6 sinifli dagilim (``dist``) yaris korpusunda uretilmez.
    """
    import gnubg_distill  # noqa: PLC0415

    positions = corpus.get("positions") or []
    if not positions:
        raise PhaseExpertError("korpus pozisyon icermiyor")

    vectors: list[np.ndarray] = []
    offsets: list[int] = [0]
    best: list[int] = []
    values: list[float] = []
    equities: list[np.ndarray] = []
    skipped = 0

    for position in positions:
        candidates = position.get("candidates") or []
        label = (position.get("labels") or {}).get(context)
        if not candidates or not label:
            skipped += 1
            continue
        if label.get("mappingFailures"):
            skipped += 1
            continue
        best_index = int(label.get("bestIndex", -1))
        best_equity = label.get("bestEquity")
        if not 0 <= best_index < len(candidates) or best_equity is None:
            skipped += 1
            continue
        turn = int(position["turn"])
        block = np.empty((len(candidates), gnubg_er.VECTOR_SIZE), dtype=np.float32)
        for slot, cand in enumerate(candidates):
            block[slot] = gnubg_er.vectorize(
                cand["board"],
                int(cand["whiteOff"]),
                int(cand["blackOff"]),
                perspective=turn,
            )
        raw = label.get("equities") or []
        column = np.full(len(candidates), np.nan, dtype=np.float32)
        for slot, value in enumerate(raw[: len(candidates)]):
            if value is not None:
                column[slot] = float(value)
        vectors.append(block)
        offsets.append(offsets[-1] + len(candidates))
        best.append(best_index)
        values.append(float(best_equity))
        equities.append(column)

    if not best:
        raise PhaseExpertError("korpus egitilebilir ornek uretmedi")

    x = np.concatenate(vectors).astype(np.float32, copy=False)
    return gnubg_distill.PolicyDataset(
        x=x,
        offsets=np.asarray(offsets, dtype=np.int64),
        best=np.asarray(best, dtype=np.int32),
        y=np.asarray(values, dtype=np.float32),
        meta={
            "kind": "race",
            "context": context,
            "skipped": skipped,
            "positions": int(len(best)),
            "vectors": int(x.shape[0]),
        },
        cand_equity=np.concatenate(equities).astype(np.float32, copy=False),
    )


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def load_warm_start(model, path: Path) -> dict[str, Any]:
    """``checkpoint.pt`` agirliklarini modele **gevsek** yukler.

    ``rank_head`` gibi egitim-disi kafalar kaynakta/hedefte olmayabilir; bu
    yuzden ``strict=False`` kullanilir ve eksik/fazla anahtarlar raporlanir.
    """
    import torch  # noqa: PLC0415

    payload = torch.load(Path(path), map_location="cpu", weights_only=False)
    state = payload.get("model") if isinstance(payload, dict) else None
    if state is None:
        raise PhaseExpertError("checkpoint 'model' durumu icermiyor: %s" % (path,))
    result = model.load_state_dict(state, strict=False)
    return {
        "path": str(path),
        "missing": list(result.missing_keys),
        "unexpected": list(result.unexpected_keys),
    }


def train_expert(
    dataset,
    *,
    profile: str = "large",
    warm_start: Path | None = None,
    steps: int = 20000,
    lr: float = 1e-3,
    batch: int = 64,
    value_weight: float = 0.5,
    dist_weight: float = 0.0,
    policy_temperature: float = 0.0,
    value_target: str = "auto",
    value_listwise_weight: float = 0.0,
    value_listwise_temperature: float = 0.05,
    rank_weight: float = 0.0,
    rank_target: str = "policy",
    val_fraction: float = 0.1,
    patience: int = 5,
    eval_every: int = 500,
    weight_decay: float = 0.0,
    lr_schedule: str = "cosine",
    lr_final_ratio: float = 0.1,
    seed: int = 0,
    device: str = "cpu",
    symmetry: bool = False,
    symmetry_mode: str = "basis",
    quiet: bool = False,
    checkpoint: Path | None = None,
    checkpoint_every: int = 0,
    resume: bool = False,
) -> tuple[Any, dict[str, Any]]:
    """Bir uzman agi egitir; ``(model, report)`` dondurur."""
    import gnubg_distill  # noqa: PLC0415
    from model import CAPACITY_PROFILES, VECTOR_SIZE, build_model, parameter_count  # noqa: PLC0415

    if profile not in CAPACITY_PROFILES:
        raise PhaseExpertError("bilinmeyen profil: %r" % (profile,))
    if len(dataset) == 0:
        raise PhaseExpertError("egitim kumesi bos")

    model = build_model(
        VECTOR_SIZE,
        seed=seed,
        output_version=2,
        profile=profile,
        symmetry=symmetry,
        symmetry_mode=symmetry_mode,
    )
    warm = load_warm_start(model, warm_start) if warm_start is not None else None

    def progress(step: int, total: int, loss: float) -> None:
        if quiet:
            return
        if step % 500 == 0 or step == total:
            print("[%s %d/%d] loss=%.6f" % (profile, step, total, loss), file=sys.stderr)

    report = gnubg_distill.train_policy_head(
        model,
        dataset,
        steps=steps,
        lr=lr,
        batch=batch,
        device=device,
        seed=seed,
        value_weight=value_weight,
        dist_weight=dist_weight,
        policy_temperature=policy_temperature,
        value_target=value_target,
        value_listwise_weight=value_listwise_weight,
        value_listwise_temperature=value_listwise_temperature,
        rank_weight=rank_weight,
        rank_target=rank_target,
        val_fraction=val_fraction,
        patience=patience,
        eval_every=eval_every,
        weight_decay=weight_decay,
        lr_schedule=lr_schedule,
        lr_final_ratio=lr_final_ratio,
        progress=progress,
        checkpoint=checkpoint,
        checkpoint_every=checkpoint_every,
        resume=resume,
    )
    report.update(
        {
            "profile": profile,
            "params": int(parameter_count(model)),
            "hidden": list(CAPACITY_PROFILES[profile]),
            "symmetry": bool(symmetry),
            "symmetryMode": str(symmetry_mode),
            "arch": model.arch,
            "device": device,
            "warmStart": warm,
            "datasetStats": dataset.stats(),
        }
    )
    if report.get("stoppedEarly") and report.get("earlyStopRatio", 1.0) < EARLY_STOP_WARN_RATIO:
        print(
            "UYARI: erken durma %d/%d adimda tetiklendi (%.0f%%). Bu kosu "
            "yakinsamamis olabilir; sabit adim icin --patience 0 kullanin."
            % (
                report["stepsRun"],
                steps,
                100.0 * report["earlyStopRatio"],
            ),
            file=sys.stderr,
        )
    return model, report


# ----------------------------------------------------------------------
# Degerlendirme
# ----------------------------------------------------------------------


def validation_indices(count: int, *, val_fraction: float, seed: int) -> np.ndarray:
    """``train_policy_head`` ile **birebir** ayni dogrulama bolmesi.

    Ayirma ``np.random.default_rng(seed).permutation(n)`` ile yapilir; ayni
    tohum ayni kumeyi verir. Uzman ile taban agi ayni bolmede karsilastirmak
    icin bu fonksiyon tek kaynaktir.
    """
    if not 0.0 <= val_fraction < 1.0:
        raise PhaseExpertError("val_fraction [0, 1) araliginda olmali")
    n_val = int(round(count * val_fraction)) if val_fraction > 0 else 0
    if n_val >= count:
        raise PhaseExpertError("val_fraction tum veri kumesini ayiriyor")
    perm = np.random.default_rng(seed).permutation(count)
    return np.sort(perm[:n_val]) if n_val else np.arange(count)


def evaluate_dataset(
    model,
    dataset,
    *,
    val_fraction: float = 0.1,
    seed: int = 0,
    batch: int = 64,
    device: str = "cpu",
) -> dict[str, Any]:
    """Dogrulama bolmesinde top-1, deger MSE ve ER olcer.

    ER, secilen hamlenin gnubg equity'si ile en iyi hamlenin equity'si
    arasindaki farkin ortalamasidir (``cand_equity`` varsa). Etiketsiz
    adaylar ER'ye katilmaz.
    """
    import torch  # noqa: PLC0415
    import torch.nn.functional as F  # noqa: PLC0415

    import gnubg_distill  # noqa: PLC0415

    if len(dataset) == 0:
        raise PhaseExpertError("degerlendirilecek veri kumesi bos")
    sel_all = validation_indices(len(dataset), val_fraction=val_fraction, seed=seed)

    counts = np.diff(np.asarray(dataset.offsets, dtype=np.int64))
    starts = np.asarray(dataset.offsets[:-1], dtype=np.int64)
    flat = np.asarray(dataset.x, dtype=np.float32)
    best = np.asarray(dataset.best, dtype=np.int64)
    y = np.asarray(dataset.y, dtype=np.float32)
    cand_equity = (
        np.asarray(dataset.cand_equity, dtype=np.float32)
        if dataset.has_cand_equity()
        else None
    )

    model.eval()
    model.to(device)
    correct = 0
    value_sum = 0.0
    er_sum = 0.0
    er_count = 0
    with torch.no_grad():
        for offset in range(0, int(sel_all.size), batch):
            sel = sel_all[offset : offset + batch]
            k = int(sel.size)
            width = int(counts[sel].max())
            xb = np.zeros((k, width, flat.shape[1]), dtype=np.float32)
            mb = np.zeros((k, width), dtype=bool)
            for row, index in enumerate(sel):
                start = int(starts[index])
                count = int(counts[index])
                xb[row, :count] = flat[start : start + count]
                mb[row, :count] = True
            # F8-47: model **2-B** girdi bekler. ``HigginsNet.forward``
            # ``x.index_select(1, flip_index)`` ile 221'lik ozellik eksenini
            # cevirir; 3-B ``[k, width, 221]`` verilirse indeks aday eksenine
            # uygulanir ve ``width < 221`` olan her partide CUDA device-side
            # assert patlar. Egitim de ayni sekilde duzlestirir
            # (``gnubg_distill._batch_tensors``).
            out = model(torch.from_numpy(xb).reshape(-1, flat.shape[1]).to(device))
            probs = out[0].reshape(k, width, -1)
            logits = out[1].reshape(k, width).masked_fill(
                ~torch.from_numpy(mb).to(device), -1e9
            )
            pick = (
                torch.from_numpy(best[sel])
                .to(device)
                .view(-1, 1, 1)
                .expand(-1, 1, probs.shape[-1])
            )
            best_probs = probs.gather(1, pick).squeeze(1)
            value_sum += float(
                F.mse_loss(
                    gnubg_distill.equity_of_probs(best_probs),
                    torch.from_numpy(y[sel]).to(device),
                )
                .to("cpu")
            ) * k
            chosen = torch.argmax(logits, dim=1).to("cpu").numpy()
            correct += int((chosen == best[sel]).sum())
            if cand_equity is not None:
                for row, index in enumerate(sel):
                    start = int(starts[index])
                    equity = cand_equity[start + int(chosen[row])]
                    if np.isfinite(equity):
                        er_sum += float(y[index]) - float(equity)
                        er_count += 1

    total = int(sel_all.size)
    return {
        "positions": total,
        "top1": correct / total if total else float("nan"),
        "valueMse": value_sum / total if total else float("nan"),
        "er": (er_sum / er_count) if er_count else None,
        "erPositions": er_count,
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def _write_json(path: Path, payload: Any) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="\n") as fh:
        json.dump(payload, fh, indent=2, sort_keys=True, ensure_ascii=False)
        fh.write("\n")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="phase_experts", description="Faz uzmanlari (F8-15)"
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_race = sub.add_parser("race-npz", help="yaris korpusu JSON -> politika npz")
    p_race.add_argument("--corpus", type=Path, required=True)
    p_race.add_argument("--out", type=Path, required=True)
    p_race.add_argument("--context", default="money")
    p_race.add_argument(
        "--val-out",
        type=Path,
        default=None,
        help="verilirse korpus egitim/dogrulama olarak ikiye ayrilir",
    )
    p_race.add_argument("--val-fraction", type=float, default=0.2)
    p_race.add_argument("--seed", type=int, default=0)

    p_stats = sub.add_parser("stats", help="faz dagilimini yazdir")
    p_stats.add_argument("--data", type=Path, required=True)
    p_stats.add_argument("--out", type=Path, default=None)

    p_split = sub.add_parser(
        "prepare", help="global egitim/dogrulama ayrimi + uzman bolumlemesi"
    )
    p_split.add_argument("--data", type=Path, required=True)
    p_split.add_argument("--out-dir", type=Path, required=True)
    p_split.add_argument("--val-fraction", type=float, default=0.1)
    p_split.add_argument("--seed", type=int, default=0)
    p_split.add_argument(
        "--extra-race",
        type=Path,
        default=None,
        help="race grubunun egitim tarafina eklenecek ek npz (yaris korpusu)",
    )

    p_train = sub.add_parser("train", help="tek uzman egit")
    p_train.add_argument("--data", type=Path, required=True)
    p_train.add_argument("--out-dir", type=Path, required=True)
    p_train.add_argument("--profile", default="large")
    p_train.add_argument("--warm-start", type=Path, default=None)
    p_train.add_argument("--steps", type=int, default=20000)
    p_train.add_argument("--lr", type=float, default=1e-3)
    p_train.add_argument("--batch", type=int, default=64)
    p_train.add_argument("--value-weight", type=float, default=0.5)
    p_train.add_argument("--dist-weight", type=float, default=0.0)
    p_train.add_argument("--policy-temperature", type=float, default=0.0)
    p_train.add_argument(
        "--value-target",
        default="auto",
        choices=["auto", "gnubg", "3t", "3t-cal", "cand"],
        help=(
            "deger kafasi hedefi (F8-12/F8-32): 'auto' = 'gnubg' (en iyi "
            "hamlenin equity'si); 'cand' = aday basina equity (F8-32)"
        ),
    )
    p_train.add_argument(
        "--value-listwise-weight",
        type=float,
        default=0.0,
        help=(
            "F8-34: deger kafasina listwise siralama terimi ekler -- "
            "KL(softmax(cand_equity/T) || softmax(equity_of_probs/T)). "
            "MSE olcege duyarli; bu terim secimi belirleyen kucuk farklari "
            "dogrudan optimize eder. Yalnizca --value-target cand ile anlamli"
        ),
    )
    p_train.add_argument(
        "--value-listwise-temperature",
        type=float,
        default=0.05,
        help="listwise deger teriminin softmax sicakligi (varsayilan 0,05)",
    )
    p_train.add_argument("--val-fraction", type=float, default=0.1)
    p_train.add_argument("--patience", type=int, default=5)
    p_train.add_argument(
        "--rank-weight",
        type=float,
        default=0.0,
        help="ikili siralama teriminin agirligi (F8-50.9)",
    )
    p_train.add_argument(
        "--rank-target",
        choices=("policy", "head"),
        default="policy",
        help="siralama teriminin skoru: 'policy' = ONNX argmax (varsayilan)",
    )
    p_train.add_argument("--eval-every", type=int, default=500)
    p_train.add_argument("--weight-decay", type=float, default=0.0)
    p_train.add_argument("--lr-schedule", default="cosine")
    p_train.add_argument("--lr-final-ratio", type=float, default=0.1)
    p_train.add_argument("--seed", type=int, default=0)
    p_train.add_argument("--device", default="cpu")
    p_train.add_argument("--symmetry", action="store_true")
    p_train.add_argument("--symmetry-mode", default="basis")
    p_train.add_argument("--quiet", action="store_true")
    p_train.add_argument(
        "--checkpoint-every",
        type=int,
        default=0,
        help="F8-50.36: her N adimda out-dir/checkpoint.pt'ye ara kayit (0 = kapali)",
    )
    p_train.add_argument(
        "--resume",
        action="store_true",
        help="F8-50.36: out-dir/checkpoint.pt varsa kaldigi adimdan devam et",
    )

    p_eval = sub.add_parser("evaluate", help="dogrulama bolmesinde olc")
    p_eval.add_argument("--data", type=Path, required=True)
    p_eval.add_argument("--checkpoint", type=Path, default=None)
    p_eval.add_argument("--profile", default="large")
    p_eval.add_argument("--val-fraction", type=float, default=0.1)
    p_eval.add_argument("--seed", type=int, default=0)
    p_eval.add_argument("--batch", type=int, default=64)
    p_eval.add_argument("--device", default="cpu")
    p_eval.add_argument("--symmetry", action="store_true")
    p_eval.add_argument("--symmetry-mode", default="basis")
    p_eval.add_argument("--out", type=Path, default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "race-npz":
        import gnubg_distill  # noqa: PLC0415

        corpus = race_corpus.read_corpus(args.corpus)
        dataset = race_corpus_dataset(corpus, context=args.context)
        if args.val_out is None:
            gnubg_distill.save_policy_dataset(dataset, args.out)
            print(
                "yazildi %s (%d pozisyon, %d aday)"
                % (args.out, len(dataset), dataset.x.shape[0])
            )
            return 0
        train, val = split_dataset(
            dataset, val_fraction=args.val_fraction, seed=args.seed
        )
        gnubg_distill.save_policy_dataset(train, args.out)
        gnubg_distill.save_policy_dataset(val, args.val_out)
        print(
            "yazildi %s (%d pozisyon) + %s (%d pozisyon)"
            % (args.out, len(train), args.val_out, len(val))
        )
        return 0

    if args.command == "stats":
        import gnubg_distill  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        stats = phase_stats(dataset)
        text = json.dumps(stats, indent=2, sort_keys=True, ensure_ascii=False)
        print(text)
        if args.out is not None:
            _write_json(args.out, stats)
        return 0

    if args.command == "prepare":
        import gnubg_distill  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        extra = (
            gnubg_distill.load_policy_dataset(args.extra_race)
            if args.extra_race is not None
            else None
        )
        splits = prepare_splits(
            dataset,
            val_fraction=args.val_fraction,
            seed=args.seed,
            extra_race=extra,
        )
        args.out_dir.mkdir(parents=True, exist_ok=True)
        summary: dict[str, Any] = {
            "source": str(args.data),
            "valFraction": args.val_fraction,
            "seed": args.seed,
            "extraRace": None if args.extra_race is None else str(args.extra_race),
            "groups": {},
        }
        for name, part in (
            ("all", splits["trainAll"]),
            ("all_val", splits["valAll"]),
        ):
            path = args.out_dir / ("%s.npz" % (name,))
            gnubg_distill.save_policy_dataset(part, path)
            summary["groups"][name] = {
                "path": str(path),
                "positions": int(len(part)),
                "candidates": int(part.x.shape[0]),
            }
            print(
                "%-10s %6d pozisyon %8d aday -> %s"
                % (name, len(part), part.x.shape[0], path)
            )
        for group in EXPERTS:
            for prefix, parts in (("train", splits["train"]), ("val", splits["val"])):
                part = parts[group]
                name = "%s_%s" % (prefix, group)
                path = args.out_dir / ("%s.npz" % (name,))
                gnubg_distill.save_policy_dataset(part, path)
                summary["groups"][name] = {
                    "path": str(path),
                    "positions": int(len(part)),
                    "candidates": int(part.x.shape[0]),
                }
                print(
                    "%-10s %6d pozisyon %8d aday -> %s"
                    % (name, len(part), part.x.shape[0], path)
                )
        _write_json(args.out_dir / "prepare.json", summary)
        return 0

    if args.command == "train":
        import gnubg_distill  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        model, report = train_expert(
            dataset,
            profile=args.profile,
            warm_start=args.warm_start,
            steps=args.steps,
            lr=args.lr,
            batch=args.batch,
            value_weight=args.value_weight,
            dist_weight=args.dist_weight,
            policy_temperature=args.policy_temperature,
            value_target=args.value_target,
            value_listwise_weight=args.value_listwise_weight,
            value_listwise_temperature=args.value_listwise_temperature,
            rank_weight=args.rank_weight,
            rank_target=args.rank_target,
            val_fraction=args.val_fraction,
            patience=args.patience,
            eval_every=args.eval_every,
            weight_decay=args.weight_decay,
            lr_schedule=args.lr_schedule,
            lr_final_ratio=args.lr_final_ratio,
            seed=args.seed,
            device=args.device,
            symmetry=args.symmetry,
            symmetry_mode=args.symmetry_mode,
            quiet=args.quiet,
            checkpoint=(
                args.out_dir / "checkpoint.pt"
                if (args.checkpoint_every > 0 or args.resume)
                else None
            ),
            checkpoint_every=args.checkpoint_every,
            resume=args.resume,
        )
        args.out_dir.mkdir(parents=True, exist_ok=True)
        import torch  # noqa: PLC0415

        torch.save(
            {
                "model": model.state_dict(),
                "profile": args.profile,
                "outputVersion": 2,
                "symmetry": bool(args.symmetry),
                "symmetryMode": str(args.symmetry_mode),
                "phaseExpert": {k: v for k, v in report.items() if k != "history"},
            },
            args.out_dir / "checkpoint.pt",
        )
        _write_json(args.out_dir / "train_report.json", report)
        top1 = report.get("valTop1")
        print(
            "egitildi: valTop1 %s -> %s"
            % (
                "yok" if top1 is None else "%.4f" % float(top1),
                args.out_dir / "train_report.json",
            )
        )
        return 0

    if args.command == "evaluate":
        import gnubg_distill  # noqa: PLC0415
        from model import VECTOR_SIZE, build_model  # noqa: PLC0415

        dataset = gnubg_distill.load_policy_dataset(args.data)
        model = build_model(
            VECTOR_SIZE,
            seed=args.seed,
            output_version=2,
            profile=args.profile,
            symmetry=args.symmetry,
            symmetry_mode=args.symmetry_mode,
        )
        warm = None
        if args.checkpoint is not None:
            warm = load_warm_start(model, args.checkpoint)
        result = evaluate_dataset(
            model,
            dataset,
            val_fraction=args.val_fraction,
            seed=args.seed,
            batch=args.batch,
            device=args.device,
        )
        result.update(
            {
                "data": str(args.data),
                "checkpoint": None if args.checkpoint is None else str(args.checkpoint),
                "profile": args.profile,
                "warmStart": warm,
            }
        )
        text = json.dumps(result, indent=2, sort_keys=True, ensure_ascii=False)
        print(text)
        if args.out is not None:
            _write_json(args.out, result)
        return 0

    return 2


if __name__ == "__main__":
    raise SystemExit(main())