"""F7-117: ayri **kup agi** (kup kararlarini kendi agiyla ogren).

Neden ayri ag? F7-104, hamle kalitesinin kup kararina **transfer olmadigini**
gosterdi: 6'li dagilim + MET uzerinden kapali bicimde turetilen kup karari
(`EquityCubeAdvisor`) hamle aginin iyilesmesinden faydalanmiyor. TD-Gammon da
kupu ogrenmedi; dunya sampiyonu hedefi icin kup kararlari ayri ogrenilmeli.

Tasarim
-------
* **Girdi**: 221'lik vektor, **pre-roll** pozisyon (zar atilmamis). Zar
  beklentisi agin icinde ogrenilir; disarida 21 zar x ~20 hamle gezmek
  gerekmez (Faz 6 §10.2'deki `DiceAveraged` maliyetinin yerini alir).
* **Cikti**: 3 cubeful equity — ``noDouble``, ``doublePass``, ``doubleTake``.
  Karar bunlarin `argmax`'idir; esik/kalibrasyon ogrenilmis olur.
* **Antisimetri YOK (F8-50.39)**: F8-08'de ag :class:`model.SymmetricBackbone`
  tek koluyla ``f(Tx) = -f(x)`` zorlanmisti. Bu kup equity'leri icin
  **yanlistir**: gnubg'nin cubeful equity'leri **zar atacak oyuncunun**
  bakisindandir; ``flip_perspective`` ise **kimin zar atacagini** degistirir,
  yani ayni pozisyonun karsi bakisi degil **baska bir pozisyon** uretir.
  Olculdu (F8-50.39): ``v2-2464`` turn=+1 -> ``noDouble=+0.4790``,
  turn=-1 -> ``+0.0810``; ``-f(x)`` olsaydi ``-0.4790`` cikardi. Dahasi
  T-simetrik girdilerde (acilis tahtasi 0-0, 5-point 3-3) antisimetrik ag
  **zorunlu olarak 0** uretir; gnubg ise 5-point 3-3'te "Double, take"
  (0,1400/0,1400) der. Bu yuzden ag duz bir MLP'dir (``cube-mlp-...``).
* **Etiket**: gnubg kup analizi (`cube_er.CubeSession.analyse`). Ayni pozisyon
  farkli mac skorlari ve kup sahiplikleriyle caprazlanir; mac-farkindalik
  boylece ogrenilir. F8-50.39: baglam kapsami 4 -> 29 away baglami
  (``cube_er.EXTENDED_CONTEXTS``) ve acilis tahtasi eklendi.

Kullanim::

    python ml/cube_net.py label --out ml/runs/cube/labels.json
    python ml/cube_net.py train --labels ml/runs/cube/labels.json --out-dir ml/runs/cube
    python ml/cube_net.py measure --model ml/runs/cube/model.onnx --labels ml/runs/cube/labels.json
"""

from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Sequence

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
for _p in (str(HERE), str(REPO_ROOT)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import gnubg_er  # noqa: E402

CUBE_NET_VERSION = 1
DEFAULT_LABELS = HERE / "runs" / "cube" / "labels.json"
DEFAULT_OUT_DIR = HERE / "runs" / "cube"
DEFAULT_CORPUS = HERE / "artifacts" / "reference_corpus_v2.json"

#: Etiket sutunlari: cubeful equity'ler (bizim bakisimizdan). **Veri formati**
#: budur ve degismez; eski `labels.json` dosyalari geriye uyumludur.
TARGET_ORDER = ("noDouble", "doublePass", "doubleTake")
TARGET_COUNT = len(TARGET_ORDER)

#: Agin **ogrendigi** ciktilar. `doublePass` bilerek disarida: degeri her zaman
#: `cubeValue`'a esit bir **sabittir** (8000 etiketli vakanin tamaminda 1,0;
#: std 0,0000). F8-08'de bu sabiti antisimetrik ag temsil edemiyordu
#: (`c = -c`); F8-50.39'de antisimetri kalkti ama `doublePass` yine de
#: ogrenilmez: sabit bir hedefe gradyan harcamak yerine karar aninda
#: `cubeValue`'dan yeniden kurulur (etiketin `doublePass` sutunu zaten tam
#: olarak `cubeValue`'dur).
NET_TARGET_ORDER = ("noDouble", "doubleTake")
NET_TARGET_COUNT = len(NET_TARGET_ORDER)
NET_TARGET_INDEX = tuple(TARGET_ORDER.index(name) for name in NET_TARGET_ORDER)

#: Karar esigi: iki eylem arasindaki fark bundan kucukse **ciftlememe**
#: tercih edilir (muhafazakar; gnubg de esitlikte no-double yazar).
DECISION_EPS = 1e-9

#: F8-11: cubeful equity'ler kup degerine gore normalize. ``decide`` bu birimde
#: calisir; gercek puan icin sonuc ``cubeValue`` ile carpilir.
NORMALIZED_CUBE = 1.0

#: Karar kaybi agirligi ve marji. Olculen metrik **karar kaybi**, equity
#: MSE'si degil; bu yuzden MSE'ye ek olarak marj uzerinde bir hinge terimi
#: eklenir. Marj `min(cubeValue, doubleTake) - noDouble`; isaret hedef
#: kararla ayni olmali ve en az `HINGE_MARGIN` kadar uzakta olmali.
#:
#: Agirlik taramasi (8000 adim, held-out `valActionAgreement`):
#: 0 -> 0,9064; 0,5 -> 0,9615; 1 -> 0,9704; 2 -> 0,9718; 4 -> 0,9726;
#: 8 -> 0,9725. 4,0'da doyuma ulasiyor; 8,0 daha kotu `valMse` veriyor.
DEFAULT_DECISION_WEIGHT = 4.0
HINGE_MARGIN = 0.05


class CubeNetError(RuntimeError):
    """Kup agi islemi yapilamadi."""


# ----------------------------------------------------------------------
# Veri
# ----------------------------------------------------------------------


@dataclass
class CubeDataset:
    """Etiketlenmis kup pozisyonlari."""

    vectors: list[list[float]]
    targets: list[list[float]]
    names: list[str]
    actions: list[str]
    takes: list[bool | None]
    meta: dict[str, Any]

    def __len__(self) -> int:
        return len(self.vectors)

    def stats(self) -> dict[str, Any]:
        counts: dict[str, int] = {}
        for action in self.actions:
            counts[action] = counts.get(action, 0) + 1
        return {
            "count": len(self),
            "actions": counts,
            "vectorSize": gnubg_er.VECTOR_SIZE,
            "targetOrder": list(TARGET_ORDER),
        }


def _case_vector(case: dict[str, Any]) -> list[float]:
    """Pre-roll pozisyonu 221'lik vektore cevirir (bizim bakisimizdan)."""
    return gnubg_er.vectorize(
        case["board"],
        int(case.get("whiteOff", 0) or 0),
        int(case.get("blackOff", 0) or 0),
        cube_value=int(case.get("cubeValue", 1) or 1),
        cube_owner=int(case.get("cubeOwner", 0) or 0),
        match_length=int(case.get("matchLength", 0) or 0),
        white_score=int(case.get("whiteScore", 0) or 0),
        black_score=int(case.get("blackScore", 0) or 0),
        is_crawford=bool(case.get("isCrawfordGame", False)),
        perspective=int(case.get("turn", 1) or 1),
    )


def _as_dict(case: Any) -> dict[str, Any]:
    """``CubeCase`` de olabilir, ``dict`` de; tek bicime indirger."""
    if isinstance(case, dict):
        return case
    to_dict = getattr(case, "to_dict", None)
    if to_dict is None:
        raise CubeNetError("vaka dict ya da CubeCase olmali: %r" % (type(case),))
    return to_dict()


def _label_one(
    payload: tuple[dict[str, Any], str, int]
) -> tuple[list[float], list[float], str, str, bool] | None:
    """Tek vakayi etiketler (paralel isci icin; kendi gnubg oturumunu kurar).

    Ayristirilamayan vaka (gnubg beklenmeyen bir metin yazdi) ``None`` doner;
    cagiran onu atlar ve ``meta["skipped"]`` icine yazar (F8-50.39).
    """
    import cube_er  # noqa: PLC0415

    case, exe, plies = payload
    session = cube_er.CubeSession(Path(exe), plies=int(plies), timeout=300)
    try:
        analysis, _text = session.analyse(case)
    except cube_er.CubeErError:
        return None
    cube_value = int(case.get("cubeValue", 1) or 1)
    return (
        _case_vector(case),
        [float(analysis[key]) for key in TARGET_ORDER],
        str(case.get("name", "case")),
        str(analysis["action"]),
        float(analysis["doubleTake"]) < float(cube_value),
    )


def label_cases(
    cases: Sequence[dict[str, Any]],
    *,
    gnubg: Path | None = None,
    plies: int = 2,
    progress: bool = False,
    workers: int = 1,
) -> CubeDataset:
    """Her vakayi gnubg kup analiziyle etiketler.

    gnubg'nin ``Proper cube action`` metni **karar** etiketidir; ``noDouble`` /
    ``doublePass`` / ``doubleTake`` satirlari ise **regresyon hedefidir**.
    Ikisi de saklanir: ag regresyonu ogrenir, karar `decide` ile turetilir ve
    olcumde gnubg'nin karariyla karsilastirilir.

    ``workers > 1`` iken her isci kendi gnubg surecini kurar; sonuclar **girdi
    sirasina** gore birlestirilir, boylece etiket dosyasi tek islemli kosuyla
    birebir ayni olur.
    """
    exe = Path(gnubg) if gnubg else gnubg_er.find_gnubg()
    normalized = [_as_dict(raw) for raw in cases]
    if workers > 1 and len(normalized) > 1:
        from concurrent.futures import ProcessPoolExecutor  # noqa: PLC0415

        payloads = [(case, str(exe), int(plies)) for case in normalized]
        rows: list[Any] = []
        skipped: list[str] = []
        with ProcessPoolExecutor(max_workers=int(workers)) as pool:
            for index, row in enumerate(pool.map(_label_one, payloads), start=1):
                if row is None:
                    skipped.append(str(normalized[index - 1].get("name", "case%d" % index)))
                else:
                    rows.append(row)
                if progress and index % 25 == 0:
                    print("  etiket %d/%d" % (index, len(normalized)), file=sys.stderr, flush=True)
        return CubeDataset(
            vectors=[row[0] for row in rows],
            targets=[row[1] for row in rows],
            names=[row[2] for row in rows],
            actions=[row[3] for row in rows],
            takes=[row[4] for row in rows],
            meta={
                "gnubgPlies": int(plies),
                "gnubg": str(exe),
                "workers": int(workers),
                "skipped": skipped,
            },
        )

    import cube_er  # noqa: PLC0415

    session = cube_er.CubeSession(exe, plies=plies, timeout=300)
    vectors: list[list[float]] = []
    targets: list[list[float]] = []
    names: list[str] = []
    actions: list[str] = []
    takes: list[bool | None] = []
    skipped = []
    for index, case in enumerate(normalized, start=1):
        try:
            analysis, _text = session.analyse(case)
        except cube_er.CubeErError:
            skipped.append(str(case.get("name", "case%d" % index)))
            continue
        vectors.append(_case_vector(case))
        targets.append([float(analysis[key]) for key in TARGET_ORDER])
        names.append(str(case.get("name", "case%d" % index)))
        actions.append(str(analysis["action"]))
        # gnubg "take" alanini yalnizca ciftlemek dogruyken yazar. Kabul/red
        # karari her vakada tanimli oldugu icin hedef equity'den turetiliyor:
        # kabul etmek `doubleTake`, reddetmek `cubeValue` getirir.
        cube_value = int(case.get("cubeValue", 1) or 1)
        takes.append(float(analysis["doubleTake"]) < float(cube_value))
        if progress and index % 25 == 0:
            print("  etiket %d/%d" % (index, len(normalized)), file=sys.stderr, flush=True)
    return CubeDataset(
        vectors=vectors,
        targets=targets,
        names=names,
        actions=actions,
        takes=takes,
        meta={"gnubgPlies": int(plies), "gnubg": str(exe), "skipped": skipped},
    )


def save_dataset(dataset: CubeDataset, path: Path) -> Path:
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "version": CUBE_NET_VERSION,
        "targetOrder": list(TARGET_ORDER),
        "meta": dataset.meta,
        "stats": dataset.stats(),
        "cases": [
            {
                "name": name,
                "vector": vector,
                "target": target,
                "action": action,
                "take": take,
            }
            for name, vector, target, action, take in zip(
                dataset.names, dataset.vectors, dataset.targets, dataset.actions, dataset.takes
            )
        ],
    }
    path.write_text(json.dumps(payload, ensure_ascii=False) + "\n", encoding="utf-8")
    return path


def load_dataset(path: Path) -> CubeDataset:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    if int(payload.get("version", 0)) != CUBE_NET_VERSION:
        raise CubeNetError("desteklenmeyen etiket surumu: %r" % (payload.get("version"),))
    cases = payload["cases"]
    return CubeDataset(
        vectors=[list(c["vector"]) for c in cases],
        targets=[list(c["target"]) for c in cases],
        names=[str(c["name"]) for c in cases],
        actions=[str(c["action"]) for c in cases],
        takes=[c.get("take") for c in cases],
        meta=dict(payload.get("meta") or {}),
    )


def merge_datasets(first: CubeDataset, second: CubeDataset) -> CubeDataset:
    """Iki etiket kumesini birlestirir; **ayni adli** vakalar tekrarlanmaz.

    ``second`` kazanir (yeni kosu eski kaydin uzerine yazar). Adlar korunur,
    boylece ``--merge`` ile tekrar tekrar kosmak veri cogaltmaz (F8-50.39).
    """
    index = {name: i for i, name in enumerate(first.names)}
    vectors = list(first.vectors)
    targets = list(first.targets)
    names = list(first.names)
    actions = list(first.actions)
    takes = list(first.takes)
    for i, name in enumerate(second.names):
        if name in index:
            j = index[name]
            vectors[j] = second.vectors[i]
            targets[j] = second.targets[i]
            actions[j] = second.actions[i]
            takes[j] = second.takes[i]
            continue
        index[name] = len(names)
        vectors.append(second.vectors[i])
        targets.append(second.targets[i])
        names.append(name)
        actions.append(second.actions[i])
        takes.append(second.takes[i])
    meta = dict(first.meta)
    meta.update(second.meta)
    return CubeDataset(
        vectors=vectors,
        targets=targets,
        names=names,
        actions=actions,
        takes=takes,
        meta=meta,
    )


# ----------------------------------------------------------------------
# Ag
# ----------------------------------------------------------------------


def build_cube_net(*, hidden: Sequence[int] = (256, 256, 128), seed: int | None = None):
    """Kup agini kurar: duz MLP + 2 cikti (F8-50.39).

    F8-08'de kullanilan :class:`model.SymmetricBackbone` tek kolu
    ``f(Tx) = -f(x)`` zorluyordu. Bu kup equity'leri icin **yanlis**
    (bkz. modul docstring'i): gnubg cubeful equity'leri zar atacak oyuncunun
    bakisindandir, ``flip_perspective`` ise zar atacak oyuncuyu degistirir.
    Bu yuzden govde serbest bir MLP'dir; bias'lar serbesttir.
    """
    import torch  # noqa: PLC0415
    import torch.nn as nn  # noqa: PLC0415

    if seed is not None:
        torch.manual_seed(seed)

    widths = tuple(int(w) for w in hidden)

    class CubeNet(nn.Module):
        """Iki cubeful equity (``noDouble``, ``doubleTake``); antisimetri yok."""

        output_version = 2

        def __init__(self) -> None:
            super().__init__()
            layers: list[nn.Module] = []
            prev = gnubg_er.VECTOR_SIZE
            for width in widths:
                layers.append(nn.Linear(prev, width))
                layers.append(nn.GELU())
                prev = width
            self.body = nn.Sequential(*layers)
            self.head = nn.Linear(prev, NET_TARGET_COUNT)

        @property
        def arch(self) -> str:
            return "cube-mlp-" + "-".join(str(w) for w in (gnubg_er.VECTOR_SIZE, *widths))

        def forward(self, x):
            return self.head(self.body(x))

    net = CubeNet()
    net.eval()
    return net


def parameter_count(net) -> int:
    return sum(p.numel() for p in net.parameters() if p.requires_grad)


# ----------------------------------------------------------------------
# Egitim
# ----------------------------------------------------------------------


def train_cube(
    dataset: CubeDataset,
    *,
    out_dir: Path,
    steps: int = 4000,
    lr: float = 1e-3,
    batch: int = 128,
    val_fraction: float = 0.15,
    weight_decay: float = 1e-4,
    seed: int = 0,
    device: str = "cpu",
    hidden: Sequence[int] = (256, 256, 128),
    decision_weight: float = DEFAULT_DECISION_WEIGHT,
    hinge_margin: float = HINGE_MARGIN,
    quiet: bool = False,
) -> tuple[Any, dict[str, Any]]:
    """Kup agini egitir; ``(net, report)`` dondurur.

    Kayip iki terimlidir: equity MSE'si (kalibrasyon) + karar marji uzerinde
    hinge (olculen metrik). Yalnizca ``NET_TARGET_ORDER`` sutunlari ogrenilir;
    ``doublePass`` sabit oldugu icin agdan cikarilmistir.
    """
    import numpy as np  # noqa: PLC0415
    import torch  # noqa: PLC0415

    if len(dataset) < 8:
        raise CubeNetError("en az 8 etiketli vaka gerekli: %d" % len(dataset))

    x = torch.tensor(dataset.vectors, dtype=torch.float32)
    full_y = torch.tensor(dataset.targets, dtype=torch.float32)
    y = full_y[:, list(NET_TARGET_INDEX)]
    # Etiketin `doublePass` sutunu tam olarak `cubeValue`'dur; karar marji
    # `min(cubeValue, doubleTake) - noDouble` icin gerekir.
    cube_value = full_y[:, TARGET_ORDER.index("doublePass")]
    sign = torch.tensor(
        [1.0 if action == "double" else -1.0 for action in dataset.actions],
        dtype=torch.float32,
    )

    rng = np.random.default_rng(seed)
    order = rng.permutation(len(dataset))
    n_val = max(1, int(round(len(dataset) * val_fraction)))
    val_idx = torch.tensor(order[:n_val], dtype=torch.long)
    train_idx = torch.tensor(order[n_val:], dtype=torch.long)

    net = build_cube_net(hidden=hidden, seed=seed)
    net.to(device)
    net.train()
    opt = torch.optim.Adam(
        [p for p in net.parameters() if p.requires_grad], lr=lr, weight_decay=weight_decay
    )
    sched = torch.optim.lr_scheduler.CosineAnnealingLR(opt, T_max=max(1, steps), eta_min=lr * 0.1)
    loss_fn = torch.nn.MSELoss()

    def _loss(pred, target, cube, sgn) -> Any:
        mse = loss_fn(pred, target)
        if decision_weight <= 0.0:
            return mse
        margin = torch.minimum(cube, pred[:, 1]) - pred[:, 0]
        hinge = torch.relu(hinge_margin - margin * sgn).mean()
        return mse + decision_weight * hinge

    started = time.time()
    history: list[float] = []
    best_state: dict[str, Any] | None = None
    best_val = float("inf")
    best_step = 0
    n_train = int(train_idx.numel())
    for step in range(1, steps + 1):
        sel = train_idx[torch.randint(0, n_train, (min(batch, n_train),))]
        pred = net(x[sel].to(device))
        loss = _loss(
            pred,
            y[sel].to(device),
            cube_value[sel].to(device),
            sign[sel].to(device),
        )
        opt.zero_grad(set_to_none=True)
        loss.backward()
        opt.step()
        sched.step()
        value = float(loss.detach().to("cpu"))
        history.append(value)
        if step % 250 == 0 or step == steps:
            net.eval()
            with torch.no_grad():
                val = float(
                    _loss(
                        net(x[val_idx].to(device)),
                        y[val_idx].to(device),
                        cube_value[val_idx].to(device),
                        sign[val_idx].to(device),
                    ).to("cpu")
                )
            net.train()
            if val < best_val:
                best_val = val
                best_step = step
                best_state = {k: v.detach().clone() for k, v in net.state_dict().items()}
            if not quiet:
                print(
                    "[cube %d/%d] loss=%.6f val=%.6f" % (step, steps, value, val),
                    file=sys.stderr,
                )

    if best_state is not None:
        net.load_state_dict(best_state)
    net.eval()
    with torch.no_grad():
        pred = net(x.to(device)).to("cpu")
        mse = float(loss_fn(pred, y).to("cpu"))
        mae = float(torch.mean(torch.abs(pred - y)).to("cpu"))
        val_pred = net(x[val_idx].to(device)).to("cpu")
        val_mse = float(loss_fn(val_pred, y[val_idx]).to("cpu"))
        rows = pred.tolist()
    # Karar uyumu: `decide` (min semantigi) gnubg'nin ciftle/ciftleme karariyla
    # karsilastirilir. Argmax **yanlis** olurdu: ciftleme degeri
    # `min(doublePass, doubleTake)`. `cubeValue` etiketin `doublePass`
    # sutunundan gelir (tanim geregi ona esit).
    cube_values = cube_value.tolist()
    agree = 0
    for index, equities in enumerate(rows):
        decision = decide(equities, cube_value=cube_values[index])
        ours = "double" if decision["shouldDouble"] else "no-double"
        if ours == dataset.actions[index]:
            agree += 1
    # Ayni olcut dogrulama bolumunde: tum veri uzerindeki uyum egitim
    # ornegini de kapsadigi icin tek basina iyimserdir.
    val_agree = 0
    for index in val_idx.tolist():
        decision = decide(rows[index], cube_value=cube_values[index])
        ours = "double" if decision["shouldDouble"] else "no-double"
        if ours == dataset.actions[index]:
            val_agree += 1

    report = {
        "cubeNetVersion": CUBE_NET_VERSION,
        "arch": net.arch,
        "params": int(parameter_count(net)),
        "hidden": list(hidden),
        "count": len(dataset),
        "trainCount": n_train,
        "valCount": n_val,
        "steps": int(steps),
        "bestStep": int(best_step),
        "bestValMse": best_val,
        "valMse": val_mse,
        "mse": mse,
        "mae": mae,
        "actionAgreement": agree / len(dataset),
        "valActionAgreement": val_agree / n_val,
        "elapsedSeconds": round(time.time() - started, 2),
        "device": device,
        "seed": int(seed),
        "lr": lr,
        "batch": int(batch),
        "weightDecay": weight_decay,
        "decisionWeight": decision_weight,
        "hingeMargin": hinge_margin,
        "targetOrder": list(TARGET_ORDER),
        "netTargetOrder": list(NET_TARGET_ORDER),
        "datasetStats": dataset.stats(),
        "history": history,
    }
    out_dir = Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    torch.save({"model": net.state_dict(), "cubeNet": report}, str(out_dir / "checkpoint.pt"))
    (out_dir / "train_report.json").write_text(
        json.dumps(report, indent=2, sort_keys=True), encoding="utf-8"
    )
    return net, report


def export_cube_net(net, out_path: Path, *, hidden: Sequence[int] = (256, 256, 128)) -> dict:
    """Kup agini ONNX'e yazar ve sayisal pariteyi dogrular."""
    import numpy as np  # noqa: PLC0415
    import onnxruntime as ort  # noqa: PLC0415
    import torch  # noqa: PLC0415

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    # Ihracat CPU'da yapilir: ONNX Runtime CPU oturumu ve `torch.onnx.export`
    # ayni cihazda olmali, aksi halde buffer'lar (Q_minus/Q_plus) uyusmaz.
    net.to("cpu")
    net.eval()
    dummy = torch.zeros(1, gnubg_er.VECTOR_SIZE, dtype=torch.float32)
    torch.onnx.export(
        net,
        (dummy,),
        str(out_path),
        input_names=["features"],
        output_names=["cube_equity"],
        dynamic_axes={"features": {0: "batch"}, "cube_equity": {0: "batch"}},
        opset_version=15,
        do_constant_folding=True,
        export_params=True,
    )

    import onnx  # noqa: PLC0415

    m = onnx.load(str(out_path))
    for key, value in {
        "feature_version": "1",
        "vector_size": str(gnubg_er.VECTOR_SIZE),
        "arch": net.arch,
        "trained_by": "faz7-cube-net",
        "output_version": "2",
        "cube_net_version": str(CUBE_NET_VERSION),
        "target_order": ",".join(NET_TARGET_ORDER),
        "label_target_order": ",".join(TARGET_ORDER),
        "symmetry": "none",
    }.items():
        entry = m.metadata_props.add()
        entry.key = key
        entry.value = value
    onnx.save(m, str(out_path))

    sess = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
    rng = np.random.default_rng(11)
    max_delta = 0.0
    for size in (1, 2, 13, 64):
        x = rng.standard_normal((size, gnubg_er.VECTOR_SIZE)).astype(np.float32)
        with torch.no_grad():
            expected = net(torch.from_numpy(x)).numpy()
        got = sess.run(["cube_equity"], {"features": x})[0]
        max_delta = max(max_delta, float(np.max(np.abs(expected - got))))
    if max_delta > 1e-5:
        raise CubeNetError("ONNX paritesi bozuk: |delta|=%.3e" % max_delta)
    return {"maxAbsDelta": max_delta, "arch": net.arch, "params": int(parameter_count(net))}


# ----------------------------------------------------------------------
# Karar
# ----------------------------------------------------------------------


def decide(equities: Sequence[float], *, cube_value: float = NORMALIZED_CUBE) -> dict[str, Any]:
    """Uc cubeful equity'den kup karari.

    ``shouldDouble``: ``min(doublePass, doubleTake) > noDouble``. **min**, cunku
    rakip bize en kotu cevabi secer: kabul ederse ``doubleTake``, reddederse
    ``cubeValue``; ``doublePass`` zaten ``cubeValue``'a esit oldugundan
    ``min`` ikisini birlikte temsil eder (``cube_er.double_value`` ile ayni).
    ``shouldTake`` (rakip perspektifi): kabul ``-doubleTake``, red ``-cubeValue``;
    kabul ancak ``doubleTake < cubeValue`` ise dogru.

    ``equities`` iki bicimde olabilir:

    - **3 oge** (``TARGET_ORDER``): ``noDouble, doublePass, doubleTake`` —
      etiket/gnubg analizi bicimi.
    - **2 oge** (``NET_TARGET_ORDER``): ``noDouble, doubleTake`` — agin
      ciktisi. ``doublePass`` burada **analitik** olarak ``cubeValue``'dur.

    **F8-11: birimler normalize.** gnubg'nin cubeful equity'leri kup degerine
    gore **normalize**dir: ayni pozisyon ``cubeValue`` 1, 2 ve 4 icin birebir
    ayni ``noDouble``/``doublePass``/``doubleTake`` verir (2-ply ile olculdu;
    ``doublePass`` her zaman 1,0). Bu yuzden ``cube_value`` burada **normalize
    birim**dir ve pratikte her zaman ``NORMALIZED_CUBE`` (1,0) olmalidir;
    gercek puan icin sonuc ``cubeValue`` ile carpilir. F8-11 oncesi varsayilan
    ``int = 1`` idi ve ``cubeValue > 1`` icin ``doublePass``/``shouldTake``
    yanlis birimde karsilastiriliyordu (``|doubleTake| > 1`` olan nadir
    vakalarda karar tersine donuyordu).
    """
    if len(equities) == NET_TARGET_COUNT:
        no_double, double_take = (float(v) for v in equities)
        double_pass = float(cube_value)
    elif len(equities) == TARGET_COUNT:
        no_double, double_pass, double_take = (float(v) for v in equities)
    else:
        raise CubeNetError(
            "%d ya da %d equity gerekli, %d verildi"
            % (NET_TARGET_COUNT, TARGET_COUNT, len(equities))
        )
    doubled = min(double_pass, double_take)
    should_double = doubled > no_double + DECISION_EPS
    should_take = double_take < float(cube_value) - DECISION_EPS
    return {
        "shouldDouble": bool(should_double),
        "shouldTake": bool(should_take),
        "noDouble": no_double,
        "doublePass": double_pass,
        "doubleTake": double_take,
        "bestValue": max(no_double, doubled),
        "loss": max(0.0, max(no_double, doubled) - (doubled if should_double else no_double)),
    }


def measure_cube_net(net, dataset: CubeDataset) -> dict[str, Any]:
    """Etiketli vakalarda karar uyumu ve kup equity kaybi."""
    import torch  # noqa: PLC0415

    net.eval()
    params = getattr(net, "parameters", None)
    device = next(params()).device if params is not None else torch.device("cpu")
    x = torch.tensor(dataset.vectors, dtype=torch.float32)
    with torch.no_grad():
        pred = net(x.to(device)).to("cpu").tolist()

    agree = 0
    take_agree = 0
    take_total = 0
    losses: list[float] = []
    for index, equities in enumerate(pred):
        # Etiketin `doublePass` sutunu tam olarak `cubeValue`'dur.
        cube_value = float(dataset.targets[index][TARGET_ORDER.index("doublePass")])
        decision = decide(equities, cube_value=cube_value)
        ours = "double" if decision["shouldDouble"] else "no-double"
        if ours == dataset.actions[index]:
            agree += 1
        expected_take = dataset.takes[index]
        if expected_take is not None:
            take_total += 1
            if bool(decision["shouldTake"]) == bool(expected_take):
                take_agree += 1
        # gnubg'nin cubeful equity'siyle kayip (etiket = gnubg analizi).
        # Ciftlemenin degeri `min(doublePass, doubleTake)`: rakip en kotu
        # cevabi secer.
        target = dataset.targets[index]
        doubled = min(target[1], target[2])
        best = max(target[0], doubled)
        chosen = doubled if decision["shouldDouble"] else target[0]
        losses.append(max(0.0, best - chosen))

    mean_loss = sum(losses) / len(losses) if losses else float("nan")
    return {
        "cubeNetVersion": CUBE_NET_VERSION,
        "count": len(dataset),
        "actionAgreement": agree / len(dataset) if dataset else float("nan"),
        "takeAgreement": (take_agree / take_total) if take_total else None,
        "takeCases": take_total,
        "meanCubeLoss": mean_loss,
        "maxCubeLoss": max(losses) if losses else float("nan"),
        "targetOrder": list(TARGET_ORDER),
        "netTargetOrder": list(NET_TARGET_ORDER),
    }


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def _load_positions(path: Path, limit: int | None, stride: int) -> list[dict[str, Any]]:
    payload = json.loads(Path(path).read_text(encoding="utf-8"))
    cases = payload["cases"] if isinstance(payload, dict) and "cases" in payload else payload
    if stride > 1:
        cases = cases[::stride]
    if limit is not None:
        cases = cases[:limit]
    return list(cases)


def build_parser() -> argparse.ArgumentParser:
    ap = argparse.ArgumentParser(prog="cube_net", description="F7-117: ayri kup agi")
    sub = ap.add_subparsers(dest="command", required=True)

    lab = sub.add_parser("label", help="pozisyonlari gnubg kup analiziyle etiketle")
    lab.add_argument("--corpus", type=Path, default=DEFAULT_CORPUS)
    lab.add_argument("--out", type=Path, default=DEFAULT_LABELS)
    lab.add_argument("--limit", type=int, default=400)
    lab.add_argument("--stride", type=int, default=1)
    lab.add_argument("--plies", type=int, default=2)
    lab.add_argument("--workers", type=int, default=1)
    lab.add_argument("--gnubg", default=None)
    lab.add_argument("--quiet", action="store_true")
    lab.add_argument(
        "--contexts",
        choices=["core", "extended"],
        default="core",
        help="core = 4 cekirdek baglam; extended = 29 away baglami (F8-50.39)",
    )
    lab.add_argument(
        "--include-opening",
        action="store_true",
        help="acilis tahtasini ekle (reference_corpus_v2 icinde yok)",
    )
    lab.add_argument(
        "--merge",
        type=Path,
        default=None,
        help="mevcut etiket dosyasini bu kosunun etiketleriyle birlestir",
    )

    trn = sub.add_parser("train", help="kup agini egit ve ONNX'e yaz")
    trn.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    trn.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    trn.add_argument("--steps", type=int, default=4000)
    trn.add_argument("--lr", type=float, default=1e-3)
    trn.add_argument("--batch", type=int, default=128)
    trn.add_argument("--val-fraction", type=float, default=0.15)
    trn.add_argument("--weight-decay", type=float, default=1e-4)
    trn.add_argument("--seed", type=int, default=0)
    trn.add_argument("--device", default="cpu", choices=["cpu", "cuda"])
    trn.add_argument("--hidden", default="256,256,128")
    trn.add_argument("--quiet", action="store_true")
    trn.add_argument(
        "--decision-weight",
        type=float,
        default=DEFAULT_DECISION_WEIGHT,
        help="karar marji hinge teriminin agirligi (0 = yalniz MSE)",
    )
    trn.add_argument("--hinge-margin", type=float, default=HINGE_MARGIN)

    mea = sub.add_parser("measure", help="etiketli vakalarda karar uyumunu olc")
    mea.add_argument("--model", type=Path, default=DEFAULT_OUT_DIR / "model.onnx")
    mea.add_argument("--labels", type=Path, default=DEFAULT_LABELS)
    mea.add_argument("--out", type=Path, default=None)

    pan = sub.add_parser(
        "decide-panel",
        help="kup agini 400 vakalik panele uygula; cube_er.py measure icin karar yaz",
    )
    pan.add_argument("--model", type=Path, default=DEFAULT_OUT_DIR / "model.onnx")
    pan.add_argument("--corpus", type=Path, default=cube_er_corpus_default())
    pan.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR / "panel_decisions.json")
    pan.add_argument("--limit", type=int, default=None)

    exp = sub.add_parser("export", help="checkpoint.pt'yi yeniden egitmeden ONNX'e yaz")
    exp.add_argument("--checkpoint", type=Path, default=DEFAULT_OUT_DIR / "checkpoint.pt")
    exp.add_argument("--out", type=Path, default=DEFAULT_OUT_DIR / "model.onnx")
    exp.add_argument("--hidden", default=None, help="varsayilan: checkpoint'teki genislikler")
    return ap


def _parse_hidden(text: str) -> tuple[int, ...]:
    widths = tuple(int(chunk) for chunk in str(text).split(",") if chunk.strip())
    if not widths:
        raise CubeNetError("--hidden bos olamaz")
    return widths


def cube_er_corpus_default() -> Path:
    """`cube_er` panel korpusunun varsayilan yolu (tek kaynak)."""
    import cube_er  # noqa: PLC0415

    return REPO_ROOT / cube_er.CUBE_CORPUS_PATH


def decide_panel(
    model: Path,
    corpus: Path,
    *,
    limit: int | None = None,
) -> dict[str, Any]:
    """Kup agini panele uygular ve `cube_er.py measure` biciminde karar yazar.

    `cube_er.measure_cube` yalnizca `shouldDouble` / `shouldTake` alanlarini
    okur; boylece kup agi, deger agi + sezgisel kuralin olculdugu **ayni**
    panelde ve **ayni** ER tanimiyla olculur.
    """
    import onnxruntime as ort  # noqa: PLC0415

    cases = _load_positions(Path(corpus), limit, 1)
    vectors = [_case_vector(case) for case in cases]
    sess = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    pred = sess.run(["cube_equity"], {"features": vectors})[0].tolist()

    rows: list[dict[str, Any]] = []
    doubles = 0
    takes = 0
    for case, equities in zip(cases, pred):
        cube_value = int(case.get("cubeValue", 1) or 1)
        decision = decide(equities, cube_value=cube_value)
        doubles += int(decision["shouldDouble"])
        takes += int(decision["shouldTake"])
        rows.append(
            {
                "name": str(case.get("name", "case")),
                "shouldDouble": decision["shouldDouble"],
                "shouldTake": decision["shouldTake"],
                "equityNoDouble": decision["noDouble"],
                "equityDoubleTake": decision["doubleTake"],
                "equityDoublePass": decision["doublePass"],
            }
        )
    return {
        "model": str(model),
        "cases": rows,
        "count": len(rows),
        "doubleCount": doubles,
        "takeCount": takes,
        "netTargetOrder": list(NET_TARGET_ORDER),
    }


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)

    if args.command == "label":
        import cube_er  # noqa: PLC0415

        positions = _load_positions(Path(args.corpus), args.limit, args.stride)
        if args.contexts == "extended":
            cases = cube_er.build_extended_cube_corpus(
                positions, include_opening=args.include_opening
            )
        else:
            if args.include_opening:
                positions = [cube_er.opening_position()] + list(positions)
            cases = cube_er.build_cube_corpus(positions)
        if not args.quiet:
            print("kup vakasi: %d" % len(cases), file=sys.stderr)
        dataset = label_cases(
            cases,
            gnubg=Path(args.gnubg) if args.gnubg else None,
            plies=args.plies,
            progress=not args.quiet,
            workers=args.workers,
        )
        if args.merge is not None:
            dataset = merge_datasets(load_dataset(Path(args.merge)), dataset)
        path = save_dataset(dataset, Path(args.out))
        print("etiket: %s (%d vaka)" % (path, len(dataset)))
        return 0

    if args.command == "train":
        dataset = load_dataset(Path(args.labels))
        net, report = train_cube(
            dataset,
            out_dir=Path(args.out_dir),
            steps=args.steps,
            lr=args.lr,
            batch=args.batch,
            val_fraction=args.val_fraction,
            weight_decay=args.weight_decay,
            seed=args.seed,
            device=args.device,
            hidden=_parse_hidden(args.hidden),
            quiet=args.quiet,
            decision_weight=args.decision_weight,
            hinge_margin=args.hinge_margin,
        )
        parity = export_cube_net(net, Path(args.out_dir) / "model.onnx", hidden=_parse_hidden(args.hidden))
        (Path(args.out_dir) / "parity.json").write_text(
            json.dumps(parity, indent=2, sort_keys=True), encoding="utf-8"
        )
        print(
            "kup agi: params=%d valMse=%.6f karar uyumu=%.4f"
            % (report["params"], report["valMse"], report["actionAgreement"])
        )
        return 0

    if args.command == "decide-panel":
        payload = decide_panel(Path(args.model), Path(args.corpus), limit=args.limit)
        out = Path(args.out)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(
            json.dumps(payload, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
        )
        print(
            "panel karari: %d vaka, %d ciftle, %d kabul -> %s"
            % (payload["count"], payload["doubleCount"], payload["takeCount"], out)
        )
        return 0

    if args.command == "export":
        import torch  # noqa: PLC0415

        payload = torch.load(str(args.checkpoint), map_location="cpu", weights_only=False)
        report = dict(payload.get("cubeNet") or {})
        hidden = (
            _parse_hidden(args.hidden)
            if args.hidden
            else tuple(int(w) for w in (report.get("hidden") or (256, 256, 128)))
        )
        net = build_cube_net(hidden=hidden)
        net.load_state_dict(payload["model"])
        net.eval()
        parity = export_cube_net(net, Path(args.out), hidden=hidden)
        Path(str(args.out) + ".parity.json").write_text(
            json.dumps(parity, indent=2, sort_keys=True), encoding="utf-8"
        )
        print(
            "kup agi ihrac: %s (params=%d, delta=%.2e)"
            % (args.out, parity["params"], parity["maxAbsDelta"])
        )
        return 0

    if args.command == "measure":
        import onnxruntime as ort  # noqa: PLC0415
        import torch  # noqa: PLC0415

        dataset = load_dataset(Path(args.labels))
        sess = ort.InferenceSession(str(args.model), providers=["CPUExecutionProvider"])
        x = torch.tensor(dataset.vectors, dtype=torch.float32).numpy()
        pred = sess.run(["cube_equity"], {"features": x})[0].tolist()

        class _Wrapper:
            def eval(self):
                return self

            def __call__(self, tensor):
                return torch.tensor(pred, dtype=torch.float32)

        report = measure_cube_net(_Wrapper(), dataset)
        report["model"] = str(args.model)
        out = Path(args.out) if args.out else Path(args.model).with_name("measure.json")
        out.write_text(json.dumps(report, indent=2, sort_keys=True), encoding="utf-8")
        print(
            "karar uyumu=%.4f kup kaybi=%.4f -> %s"
            % (report["actionAgreement"], report["meanCubeLoss"], out)
        )
        return 0

    raise CubeNetError("bilinmeyen komut: %r" % (args.command,))


if __name__ == "__main__":
    raise SystemExit(main())
