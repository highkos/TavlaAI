"""F8-15 -- faz bolumlemesi (phase split).

``large`` taban agi tek bir agdir ve 30K/100K korpuslari yapisal olarak
temas agirliklidir. Bu modul, egitim korpusundaki her pozisyonu fazina
gore ayirir; boylece faz bazli uzman aglar ayni veriden egitilebilir.

Faz etiketi ``er_harness.classify_phase`` ile ayni tanimi kullanir
(bar > bearoff > closed > race > contact). Faz, 221'lik ozellik
vektorunden **tahta geri cozulerek** hesaplanir; korpusta tahta
saklanmadigi icin bu tek yol. ``devectorize`` ``gnubg_er.vectorize``
fonksiyonunun tam tersidir ve 1000 rastgele pozisyonda bit-bazinda
dogrulanmistir (``test_phase_split.py``).

Neden gerekli: 100K korpusunun faz dagilimi contact %64,8 / bar %32,9 /
bearoff %1,4 / race %0,8. Yarim kalan tek sey yaris verisidir; taban ag
purerace pozisyonlarinda top-1 0,4639'da kalir (F8-14 raporu).
"""

from __future__ import annotations

from typing import Iterable, Sequence

import numpy as np

import gnubg_er
from er_harness import classify_phase

PHASE_SPLIT_VERSION = 1

#: ``gnubg_er`` vektor yerlesimi (VectorLayout ile ayni).
ACTIVE_OFFSET = 0
OPP_OFFSET = 96
ACTIVE_BAR = 192
OPP_BAR = 193
ACTIVE_OFF = 194
OPP_OFF = 195

#: Bar tasi ve borne-off olcekleri (``_vectorize_fast`` ile ayni).
BAR_SCALE = 2.0
OFF_SCALE = 15.0

#: Faz -> uzman grup. ``other`` = bar + bearoff + closed.
PHASE_GROUPS = {
    "contact": ("contact",),
    "race": ("race",),
    "other": ("bar", "bearoff", "closed"),
}

#: Grup -> fazlar (ters arama icin).
GROUP_OF_PHASE = {phase: group for group, phases in PHASE_GROUPS.items() for phase in phases}

GROUPS = ("contact", "race", "other")


class PhaseSplitError(ValueError):
    """Faz bolumlemesi girdisi gecersiz."""


def _slot_count(vector: Sequence[float], offset: int, base: int) -> int:
    """Bir noktanin tas sayisini dort slot'tan geri cozer.

    Slot semantigi (``_vectorize_fast``): ``s0 = (n == 1)``,
    ``s1 = (n >= 2)``, ``s2 = (n >= 3)``, ``s3 = (n - 3) / 2``.
    """
    s0 = vector[offset + base]
    s1 = vector[offset + base + 1]
    s2 = vector[offset + base + 2]
    s3 = vector[offset + base + 3]
    if s2 >= 0.5:
        return 3 + int(round(s3 * BAR_SCALE))
    if s1 >= 0.5:
        return 2
    if s0 >= 0.5:
        return 1
    return 0


def devectorize(vector: Sequence[float], perspective: int = 1) -> tuple[list[int], int, int]:
    """221'lik ozellik vektorunu ``(board, white_off, black_off)`` ucluesune cevirir.

    ``perspective`` +1 ise vektorun "aktif" ekseni Beyaz'dir; -1 ise Siyah.
    Donen tahta her zaman mutlak Beyaz cercevesindedir (``board[0]`` =
    Beyaz bar, ``board[25]`` = Siyah bar, pozitif = Beyaz).
    """
    if perspective not in (1, -1):
        raise PhaseSplitError("perspective +1 veya -1 olmali: %r" % (perspective,))
    if len(vector) != gnubg_er.VECTOR_SIZE:
        raise PhaseSplitError(
            "vektor uzunlugu %d olmali, %d geldi" % (gnubg_er.VECTOR_SIZE, len(vector))
        )

    board = [0] * 26
    for j in range(1, 25):
        base = 4 * (j - 1)
        active_n = _slot_count(vector, ACTIVE_OFFSET, base)
        opp_n = _slot_count(vector, OPP_OFFSET, base)
        point = (25 - j) if perspective > 0 else j
        if active_n:
            board[point] = active_n if perspective > 0 else -active_n
        if opp_n:
            board[point] = -opp_n if perspective > 0 else opp_n

    active_bar = int(round(vector[ACTIVE_BAR] * BAR_SCALE))
    opp_bar = int(round(vector[OPP_BAR] * BAR_SCALE))
    active_off = int(round(vector[ACTIVE_OFF] * OFF_SCALE))
    opp_off = int(round(vector[OPP_OFF] * OFF_SCALE))

    if perspective > 0:
        board[0] = active_bar
        board[25] = -opp_bar
        return board, active_off, opp_off
    board[0] = opp_bar
    board[25] = -active_bar
    return board, opp_off, active_off


def phase_of_vector(vector: Sequence[float], perspective: int = 1) -> str:
    """Ozellik vektorunun fazini dondurur (``classify_phase`` tanimi)."""
    board, _, _ = devectorize(vector, perspective)
    return classify_phase(board, 1 if perspective > 0 else -1)


def group_of_phase(phase: str) -> str:
    """Fazi uzman gruba esler."""
    try:
        return GROUP_OF_PHASE[phase]
    except KeyError:
        raise PhaseSplitError("bilinmeyen faz: %r" % (phase,)) from None


def label_phases(vectors: Iterable[Sequence[float]], perspective: int = 1) -> np.ndarray:
    """Her vektor icin faz etiketi uretir (``dtype=object`` dizi)."""
    out = [phase_of_vector(v, perspective) for v in vectors]
    return np.asarray(out, dtype=object)


def group_masks(phases: Sequence[str]) -> dict[str, np.ndarray]:
    """Faz listesinden grup basina boolean maske uretir."""
    phases = np.asarray(phases, dtype=object)
    masks: dict[str, np.ndarray] = {}
    for group in GROUPS:
        mask = np.zeros(len(phases), dtype=bool)
        for phase in PHASE_GROUPS[group]:
            mask |= phases == phase
        masks[group] = mask
    return masks


def phase_histogram(phases: Sequence[str]) -> dict[str, int]:
    """Faz sayimlari (sabit anahtar sirasi)."""
    counts = {phase: 0 for phase in GROUP_OF_PHASE}
    for phase in phases:
        if phase not in counts:
            raise PhaseSplitError("bilinmeyen faz: %r" % (phase,))
        counts[phase] += 1
    return counts


def group_histogram(phases: Sequence[str]) -> dict[str, int]:
    """Grup sayimlari."""
    counts = {group: 0 for group in GROUPS}
    for phase in phases:
        counts[group_of_phase(phase)] += 1
    return counts


def split_dataset(dataset, phases: Sequence[str]) -> dict[str, object]:
    """``OpeningDataset`` benzeri bir veri kumesini gruplara boler.

    ``dataset.subset(mask)`` boolean maske bekler; burada o sozlesme
    kullanilir. Donen sozluk grup -> alt kume.
    """
    if len(phases) != len(dataset):
        raise PhaseSplitError(
            "faz sayisi (%d) veri kumesiyle (%d) uyusmuyor" % (len(phases), len(dataset))
        )
    return {group: dataset.subset(mask) for group, mask in group_masks(phases).items()}


def check_groups(phases: Sequence[str], *, min_per_group: int = 1) -> list[str]:
    """Grup basina asgari ornek sarti; ihlalleri metin olarak dondurur."""
    counts = group_histogram(phases)
    return [
        "%s: %d < %d" % (group, counts[group], min_per_group)
        for group in GROUPS
        if counts[group] < min_per_group
    ]
