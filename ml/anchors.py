"""F8-25: denetimli capa (anchor) ornekleri -- ``all.npz`` yukleyicisi.

Neden var
---------
F8-24 (TD kendi kendine oyun) deger fonksiyonunu iyilestirdi ama politikayi
76-82% pozisyonda **bit-bit ayni** birakip ~20 temas/bar hatasi ekledi; v3 ER
0.005934 -> 0.012414. TD sinyali denetimli referanstan kopma egilimindedir.
Capa ornekleri her yinelemede TD orneklerine **eklenir**, boylece politika
denetimli referanstan uzaklasamaz.

Bicim (``gnubg_distill`` ile ayni)
----------------------------------
* ``x``           ``(M, 221) f32`` -- aday afterstate vektorleri
* ``offsets``     ``(N+1,) i64``   -- pozisyon ``i``'nin adaylari ``x[o_i:o_{i+1}]``
* ``best``        ``(N,) i32``     -- en iyi adayin **yerel** indeksi
* ``y``           ``(N,) f32``     -- skaler equity (teshis)
* ``dist``        ``(N, 6) f32``   -- 6 sinifli sonuc dagilimi
* ``cand_equity`` ``(M,) f32``     -- aday basina equity; etiketsiz aday ``nan``

Politika hedefi **saklanmaz**; ``softmax(cand_equity / T)`` ile turetilir.
``nan`` adaylar tamamen **atilir** (``-1e9`` ile maskelamakla esdeger), cunku
``critical.decision_margin`` / ``critical.best_equity`` ``q``'nun tumunun sonlu
olmasini ister.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

VECTOR_SIZE = 221
PROB_COUNT = 6

#: ``gnubg_distill`` varsayilani (``--policy-temperature``).
DEFAULT_TEMPERATURE = 0.05


class AnchorError(ValueError):
    """Capa veri kumesi gecersiz."""


@dataclass
class AnchorData:
    """Ham ``all.npz`` icerigi (bellek eslemeli, kopyalanmaz)."""

    x: np.ndarray
    offsets: np.ndarray
    best: np.ndarray
    y: np.ndarray
    dist: np.ndarray
    cand_equity: np.ndarray
    path: str = ""

    @property
    def positions(self) -> int:
        return int(self.offsets.shape[0] - 1)

    @property
    def candidates(self) -> int:
        return int(self.x.shape[0])


@dataclass
class AnchorSamples:
    """Egitime hazir capa ornekleri."""

    #: Deger kafasi: en iyi afterstate vektoru ``(n, 221)``.
    value_x: np.ndarray
    #: Deger kafasi: 6 sinifli sonuc dagilimi ``(n, 6)``.
    value_y: np.ndarray
    #: Karar marji (en iyi iki aday arasindaki fark); ``|E| < 2`` ise ``nan``.
    value_margin: np.ndarray
    #: Arama degeri (en iyi adayin equity'si).
    value_best_equity: np.ndarray
    #: Politika kafasi ornekleri (``replay.PolicySample``).
    policy: list[Any] = field(default_factory=list)
    #: Rapor icin sayimlar.
    report: dict[str, Any] = field(default_factory=dict)

    def __len__(self) -> int:
        return int(self.value_x.shape[0])


def load_anchor_npz(path: str | Path) -> AnchorData:
    """``all.npz`` dosyasini okur ve semayi dogrular."""
    p = Path(path)
    if not p.is_file():
        raise AnchorError("capa dosyasi yok: " + str(p))
    with np.load(p, allow_pickle=False) as d:
        missing = [k for k in ("x", "offsets", "best", "y", "dist") if k not in d.files]
        if missing:
            raise AnchorError("capa dosyasinda eksik anahtar: " + ", ".join(missing))
        x = np.asarray(d["x"], dtype=np.float32)
        offsets = np.asarray(d["offsets"], dtype=np.int64)
        best = np.asarray(d["best"], dtype=np.int32)
        y = np.asarray(d["y"], dtype=np.float32)
        dist = np.asarray(d["dist"], dtype=np.float32)
        cand_equity = (
            np.asarray(d["cand_equity"], dtype=np.float32)
            if "cand_equity" in d.files
            else np.full((x.shape[0],), np.nan, dtype=np.float32)
        )
    if x.ndim != 2 or x.shape[1] != VECTOR_SIZE:
        raise AnchorError("x bicimi (M, %d) olmali: %r" % (VECTOR_SIZE, x.shape))
    if offsets.ndim != 1 or offsets.shape[0] < 2:
        raise AnchorError("offsets en az 2 elemanli 1-B olmali")
    n = int(offsets.shape[0] - 1)
    if best.shape != (n,):
        raise AnchorError("best bicimi (%d,) olmali: %r" % (n, best.shape))
    if y.shape != (n,):
        raise AnchorError("y bicimi (%d,) olmali: %r" % (n, y.shape))
    if dist.shape != (n, PROB_COUNT):
        raise AnchorError("dist bicimi (%d, %d) olmali: %r" % (n, PROB_COUNT, dist.shape))
    if cand_equity.shape != (x.shape[0],):
        raise AnchorError(
            "cand_equity bicimi (%d,) olmali: %r" % (x.shape[0], cand_equity.shape)
        )
    if int(offsets[0]) != 0 or int(offsets[-1]) != int(x.shape[0]):
        raise AnchorError("offsets 0 ile M arasinda artan olmali")
    if np.any(np.diff(offsets) < 1):
        raise AnchorError("her pozisyonun en az 1 adayi olmali")
    if int(best.min()) < 0 or int(best.max()) >= int(np.diff(offsets).max()):
        raise AnchorError("best yerel aday araliginin disinda")
    return AnchorData(
        x=x, offsets=offsets, best=best, y=y, dist=dist,
        cand_equity=cand_equity, path=str(p),
    )


def _softmax_target(q: np.ndarray, temperature: float) -> np.ndarray:
    """``softmax(q / T)``; ``q`` sonlu olmali."""
    if temperature <= 0.0:
        raise AnchorError("temperature pozitif olmali")
    scaled = np.asarray(q, dtype=np.float64) / float(temperature)
    scaled = scaled - float(np.max(scaled))
    e = np.exp(scaled)
    s = float(np.sum(e))
    if not np.isfinite(s) or s <= 0.0:
        return np.full((q.size,), 1.0 / q.size, dtype=np.float32)
    return (e / s).astype(np.float32)


def build_anchor_samples(
    data: AnchorData,
    *,
    temperature: float = DEFAULT_TEMPERATURE,
    max_positions: int = 0,
    seed: int = 0,
    min_candidates: int = 2,
) -> AnchorSamples:
    """Capa verisinden deger ve politika ornekleri kurar.

    Args:
        data: :func:`load_anchor_npz` ciktisi.
        temperature: Politika hedefi sicakligi (``gnubg_distill`` ile ayni).
        max_positions: ``> 0`` ise rastgele bu kadar pozisyon **secer**
            (``seed`` ile deterministik). ``0`` = hepsi.
        seed: Alt ornekleme tohugu.
        min_candidates: Politika ornegi icin gereken **sonlu** aday sayisi.

    Returns:
        :class:`AnchorSamples`. ``value_*`` dizileri secilen pozisyonlarla ayni
        sirada; ``policy`` yalnizca ``min_candidates`` kosulunu saglayanlari
        icerir (``replay.PolicySample``).
    """
    from replay import PolicySample

    if min_candidates < 2:
        raise AnchorError("min_candidates en az 2 olmali")

    n = data.positions
    if n == 0:
        raise AnchorError("capa veri kumesi bos")

    if max_positions and max_positions > 0 and max_positions < n:
        rng = np.random.default_rng(int(seed))
        sel = np.sort(rng.choice(n, size=int(max_positions), replace=False))
    else:
        sel = np.arange(n, dtype=np.int64)

    offsets = data.offsets
    starts = offsets[sel]
    stops = offsets[sel + 1]
    counts = (stops - starts).astype(np.int64)

    vx: list[np.ndarray] = []
    vy: list[np.ndarray] = []
    vm: list[float] = []
    vb: list[float] = []
    policy: list[Any] = []

    skipped_value = 0
    skipped_policy = 0
    for r in range(sel.size):
        i = int(sel[r])
        s = int(starts[r])
        k = int(counts[r])
        eq = data.cand_equity[s:s + k]
        finite = np.isfinite(eq)
        n_finite = int(finite.sum())
        if n_finite < 1:
            raise AnchorError("pozisyon %d icin etiketli aday yok" % i)
        local_best = int(data.best[i])
        if local_best >= k:
            raise AnchorError("pozisyon %d: best=%d aday sayisi %d" % (i, local_best, k))
        if not finite[local_best]:
            raise AnchorError("pozisyon %d: en iyi aday etiketsiz" % i)

        # ``dist`` etiketsiz pozisyonlarda tamamen ``nan`` (F7-126); 6 sinifli
        # hedef olarak kullanilamaz, deger ornegine girmez.
        if np.all(np.isfinite(data.dist[i])):
            vx.append(data.x[s + local_best])
            vy.append(data.dist[i])
            vb.append(float(eq[local_best]))
            if n_finite >= 2:
                top2 = np.sort(eq[finite].astype(np.float64))[-2:]
                vm.append(float(top2[1] - top2[0]))
            else:
                vm.append(float("nan"))
        else:
            skipped_value += 1

        if n_finite < min_candidates:
            skipped_policy += 1
            continue
        q = eq[finite].astype(np.float32)
        policy.append(
            PolicySample(
                vectors=np.ascontiguousarray(data.x[s:s + k][finite], dtype=np.float32),
                target=_softmax_target(q, temperature),
                q=q,
            )
        )

    value_x = (
        np.stack(vx, axis=0).astype(np.float32, copy=False)
        if vx
        else np.zeros((0, VECTOR_SIZE), dtype=np.float32)
    )
    value_y = (
        np.stack(vy, axis=0).astype(np.float32, copy=False)
        if vy
        else np.zeros((0, PROB_COUNT), dtype=np.float32)
    )
    report = {
        "path": data.path,
        "positions_total": n,
        "positions_used": int(sel.size),
        "candidates_total": data.candidates,
        "value_samples": len(vx),
        "value_skipped": int(skipped_value),
        "policy_samples": len(policy),
        "policy_skipped": int(skipped_policy),
        "temperature": float(temperature),
        "min_candidates": int(min_candidates),
        "mean_candidates": float(np.mean([p.vectors.shape[0] for p in policy]))
        if policy
        else float("nan"),
    }
    return AnchorSamples(
        value_x=value_x,
        value_y=value_y,
        value_margin=np.asarray(vm, dtype=np.float64),
        value_best_equity=np.asarray(vb, dtype=np.float64),
        policy=policy,
        report=report,
    )
