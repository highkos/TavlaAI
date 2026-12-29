"""F8-50.42 -- Kaggle egitim kerneli (TavlaAI).

Bu dosya `kaggle kernels push` ile Kaggle'a gonderilir. Depo kodu ve veri
Kaggle veri seti olarak `/kaggle/input/<dataset>/` altina monte edilir;
ciktilar `/kaggle/working/` altina yazilir ve indirilebilir olur.

`push_kernel.ps1` asagidaki CONFIG blogunu kendi degerleriyle degistirir.
Kernel elle (Kaggle arayuzunden) calistirilacaksa CONFIG'i elle duzenle.

Tasarim kararlari:
  * Internet KAPALI (`enable_internet: false`). Depo ve veri veri seti
    olarak gelir; torch/numpy/onnx/onnxruntime Kaggle imajinda hazirdir.
  * Her kosu tek oturuma sigacak sekilde boyutlanir (12 saat siniri).
    `--checkpoint-every` yine de aciktir: cokme olursa checkpoint ciktida
    kalir ve sonraki oturumda `--resume` ile devam edilir.
  * T4 x2 geldiginde `seeds` listesindeki iki tohum paralel kosar
    (`CUDA_VISIBLE_DEVICES`). GPU-saati ayni kalir, duvar saati yarilanir.
    Ancak veri seti RAM'de ~14,7 GB acilir; iki kopya RAM'e sigmiyorsa
    (K2 kosusunda seed1 -9/SIGKILL ile oldu) tohumlar sirayla kosar.
"""

from __future__ import annotations

import json
import os
import subprocess
import sys
import time
from pathlib import Path

# --- push_kernel.ps1 bu blogu kendi degerleriyle degistirir -------------
CONFIG = {
    "dataset": "tavlaai-code",
    "data": "all_dagger7.npz",
    "out": "P18_gammon",
    "profile": "large",
    "steps": 500000,
    "seeds": [0],
    "lr": 0.001,
    "batch": 32,
    "value_weight": 1.0,
    "dist_weight": 2.0,
    "policy_temperature": 0.05,
    "value_listwise_weight": 0.5,
    "value_listwise_temperature": 0.05,
    "weight_decay": 0.0001,
    "lr_final_ratio": 0.1,
    "val_fraction": 0.1,
    "eval_every": 1000,
    "checkpoint_every": 5000,
    "symmetry_mode": "higgins-value",
    "device": "auto",
    "preflight": True,
}
# ------------------------------------------------------------------------

INPUT = Path("/kaggle/input")
WORK = Path("/kaggle/working")
EXTRACT = WORK / "input"


def log(message: str) -> None:
    print(f"[{time.strftime('%H:%M:%S')}] {message}", flush=True)


def ensure_extracted() -> None:
    """Veri seti zip olarak geldiyse (--dir-mode zip) calisma alanina ac."""
    if any(INPUT.rglob("phase_experts.py")):
        return
    archives = sorted(INPUT.rglob("*.zip"))
    if not archives:
        return
    import zipfile

    EXTRACT.mkdir(parents=True, exist_ok=True)
    for archive in archives:
        log(f"arsiv aciliyor: {archive.name}")
        with zipfile.ZipFile(archive) as handle:
            handle.extractall(EXTRACT)


def search_roots() -> list[Path]:
    roots = [INPUT]
    if EXTRACT.is_dir():
        roots.append(EXTRACT)
    return roots


def find_repo() -> Path:
    """`ml/phase_experts.py` iceren dizinin depo koku."""
    for root in search_roots():
        for candidate in root.rglob("phase_experts.py"):
            return candidate.parent.parent
    raise SystemExit("HATA: veri setinde ml/phase_experts.py bulunamadi")


def find_data(name: str) -> Path:
    """Veri seti icinde npz dosyasini bul (ad birebir eslesir)."""
    for root in search_roots():
        for candidate in root.rglob(name):
            return candidate
    raise SystemExit(f"HATA: veri setinde {name} bulunamadi")


def _pip_install(folder: Path, packages: list[str]) -> bool:
    for extra in ([], ["--user"]):
        code = subprocess.call(
            [
                sys.executable,
                "-m",
                "pip",
                "install",
                "--quiet",
                "--no-index",
                "--find-links",
                str(folder),
                "--no-deps",
                *extra,
                *packages,
            ]
        )
        if code == 0:
            return True
    return False


def ensure_wheels() -> None:
    """Kaggle imajinda onnxruntime ve onnxscript yok; veri setindeki tekerlekten kur.

    torch 2.11'in dynamo ONNX ihracati `onnxscript` ister; `onnxruntime` de
    parite kontrolu icin gerekir. Ikisi de imajda yok ve internet kapali.
    """
    groups = [
        ("onnxruntime", ["onnxruntime"], ["flatbuffers", "protobuf"]),
        (
            "onnxscript",
            ["onnxscript", "onnx_ir", "ml_dtypes", "typing_extensions"],
            [],
        ),
    ]
    for module, packages, fallback in groups:
        try:
            __import__(module)
            continue
        except Exception:  # noqa: BLE001
            pass
        wheels = sorted(INPUT.rglob(f"{packages[0]}-*.whl"))
        if not wheels:
            log(f"UYARI: {module} yok, tekerlek de yok -- atlanir")
            continue
        folder = wheels[0].parent
        log(f"{module} kuruluyor: {wheels[0].name}")
        for attempt in (packages, fallback):
            if not attempt:
                continue
            _pip_install(folder, attempt)
            try:
                __import__(module)
                break
            except Exception as exc:  # noqa: BLE001
                log(f"UYARI: {module} yuklenemedi ({exc})")
        try:
            module_obj = __import__(module)
            log(f"{module} {getattr(module_obj, '__version__', '?')} hazir")
        except Exception as exc:  # noqa: BLE001
            log(f"UYARI: {module} kurulamadi ({exc}) -- ilgili adim atlanir")


def dataset_memory_bytes(path: Path) -> int:
    """npz'nin RAM'de acildiginda kaplayacagi bayt (sikistirilmamis boyut)."""
    import zipfile

    try:
        with zipfile.ZipFile(path) as handle:
            return sum(info.file_size for info in handle.infolist())
    except Exception:  # noqa: BLE001
        return 0


def ram_bytes() -> int:
    try:
        for line in Path("/proc/meminfo").read_text().splitlines():
            if line.startswith("MemTotal:"):
                return int(line.split()[1]) * 1024
    except OSError:
        pass
    return 0


def parallel_limit(seeds: int, devices: int, data: Path) -> int:
    """Ayni anda kac tohum kosabilir: GPU sayisi ve RAM butcesi.

    Veri seti RAM'de ~14,7 GB acilir (x: 17,3M x 221 float32). Iki tohum
    paralel kosunca iki kopya ~29 GB ister ve cekirdek OOM ile oldurulur
    (SIGKILL, donus kodu -9). Bu yuzden RAM'e sigmiyorsa tek tohum kosar.
    """
    limit = min(seeds, max(devices, 1))
    need = dataset_memory_bytes(data)
    total = ram_bytes()
    if need and total:
        by_ram = max(1, int(total * 0.8 // need))
        limit = min(limit, by_ram)
        log(
            f"bellek: veri {need / 1024 ** 3:.1f} GB, RAM {total / 1024 ** 3:.1f} GB "
            f"-> en fazla {by_ram} tohum paralel"
        )
    return max(limit, 1)


def gpu_report() -> int:
    import torch

    if not torch.cuda.is_available():
        log("UYARI: CUDA yok -- CPU'da kosulacak (GPU kota harcanmaz)")
        return 0
    count = torch.cuda.device_count()
    for index in range(count):
        props = torch.cuda.get_device_properties(index)
        log(
            f"GPU {index}: {props.name} "
            f"{props.total_memory / 1024 ** 3:.1f} GB "
            f"sm_{props.major}{props.minor}"
        )
    log(f"torch {torch.__version__}, cuda {torch.version.cuda}, aygit {count}")
    return count


def run(cmd: list[str], env: dict[str, str] | None = None) -> int:
    log("$ " + " ".join(cmd))
    return subprocess.call(cmd, env=env)


def train_command(
    repo: Path, data: Path, out_dir: Path, seed: int, device: str
) -> list[str]:
    return [
        sys.executable,
        str(repo / "ml" / "phase_experts.py"),
        "train",
        "--data", str(data),
        "--out-dir", str(out_dir),
        "--profile", str(CONFIG["profile"]),
        "--symmetry",
        "--symmetry-mode", str(CONFIG["symmetry_mode"]),
        "--steps", str(CONFIG["steps"]),
        "--lr", str(CONFIG["lr"]),
        "--batch", str(CONFIG["batch"]),
        "--value-weight", str(CONFIG["value_weight"]),
        "--dist-weight", str(CONFIG["dist_weight"]),
        "--policy-temperature", str(CONFIG["policy_temperature"]),
        "--value-target", "cand",
        "--value-listwise-weight", str(CONFIG["value_listwise_weight"]),
        "--value-listwise-temperature", str(CONFIG["value_listwise_temperature"]),
        "--val-fraction", str(CONFIG["val_fraction"]),
        "--patience", "0",
        "--eval-every", str(CONFIG["eval_every"]),
        "--weight-decay", str(CONFIG["weight_decay"]),
        "--lr-schedule", "cosine",
        "--lr-final-ratio", str(CONFIG["lr_final_ratio"]),
        "--seed", str(seed),
        "--device", device,
        "--quiet",
        "--checkpoint-every", str(CONFIG["checkpoint_every"]),
        "--resume",
    ]


def export_command(repo: Path, out_dir: Path) -> list[str]:
    return [
        sys.executable,
        str(repo / "ml" / "export_onnx.py"),
        "--checkpoint", str(out_dir / "checkpoint.pt"),
        "--out", str(out_dir / "model.onnx"),
        "--output-version", "2",
        "--profile", str(CONFIG["profile"]),
    ]


def main() -> int:
    ensure_extracted()
    ensure_wheels()
    repo = find_repo()
    data = find_data(str(CONFIG["data"]))
    log(f"depo: {repo}")
    log(f"veri: {data} ({data.stat().st_size / 1024 ** 2:.1f} MB)")

    env = dict(os.environ)
    env["PYTHONPATH"] = os.pathsep.join(
        [str(repo / "ml"), str(repo), env.get("PYTHONPATH", "")]
    ).strip(os.pathsep)
    env["PYTHONIOENCODING"] = "utf-8"

    devices = gpu_report()
    device = str(CONFIG.get("device", "auto")).lower()
    if device == "auto":
        device = "cuda" if devices >= 1 else "cpu"
    log(f"aygit: {device}")

    if CONFIG["preflight"]:
        code = run(
            [
                sys.executable,
                str(repo / "ml" / "preflight.py"),
                *(["--gpu"] if device == "cuda" else []),
                "--data", str(data),
                "--out-dir", str(WORK),
            ],
            env=env,
        )
        if code != 0:
            log(f"HATA: on-kontrol {code} ile dondu -- egitim baslatilmadi")
            return 1

    seeds = [int(s) for s in CONFIG["seeds"]]
    parallel = parallel_limit(len(seeds), devices, data)
    log(f"tohumlar {seeds}, paralel {parallel}")

    pending: list[tuple[int, subprocess.Popen]] = []
    queue = list(seeds)
    failures: list[int] = []
    retried: set[int] = set()
    solo = False

    while queue or pending:
        limit = 1 if solo else parallel
        while queue and len(pending) < limit:
            seed = queue.pop(0)
            out_dir = WORK / str(CONFIG["out"]) / f"seed{seed}"
            out_dir.mkdir(parents=True, exist_ok=True)
            if (out_dir / "train_report.json").is_file():
                log(f"tohum {seed}: train_report var, atlandi")
                continue
            child_env = dict(env)
            if devices >= 1:
                child_env["CUDA_VISIBLE_DEVICES"] = str(len(pending) % devices)
            cmd = train_command(repo, data, out_dir, seed, device)
            log("$ " + " ".join(cmd))
            pending.append((seed, subprocess.Popen(cmd, env=child_env)))
        if not pending:
            break
        time.sleep(15)
        for item in list(pending):
            seed, proc = item
            if proc.poll() is None:
                continue
            pending.remove(item)
            if proc.returncode != 0:
                if proc.returncode == -9 and seed not in retried:
                    retried.add(seed)
                    solo = True
                    queue.append(seed)
                    log(
                        f"tohum {seed}: -9 (bellek) ile olduruldu -- "
                        "tek basina yeniden denenecek"
                    )
                    continue
                log(f"tohum {seed}: egitim {proc.returncode} ile dondu")
                failures.append(seed)
                continue
            out_dir = WORK / str(CONFIG["out"]) / f"seed{seed}"
            code = run(export_command(repo, out_dir), env=env)
            if code != 0:
                log(f"tohum {seed}: ihracat {code} ile dondu")
                failures.append(seed)
                continue
            log(f"tohum {seed}: tamam")

    summary = {"out": CONFIG["out"], "seeds": seeds, "failures": failures}
    for seed in seeds:
        report = WORK / str(CONFIG["out"]) / f"seed{seed}" / "train_report.json"
        if report.is_file():
            payload = json.loads(report.read_text(encoding="utf-8"))
            summary[f"seed{seed}"] = {
                "steps": payload.get("steps"),
                "bestStep": payload.get("bestStep"),
                "bestValCe": payload.get("bestValCe"),
                "valTop1": payload.get("valTop1"),
            }
    (WORK / "kaggle_summary.json").write_text(
        json.dumps(summary, indent=2), encoding="utf-8"
    )
    log(json.dumps(summary, indent=2))

    # checkpoint.pt ciktida kalirsa sonraki oturum --resume ile devam eder;
    # basarili kosuda gereksiz yer kaplamasin diye silinir.
    for seed in seeds:
        if seed in failures:
            continue
        checkpoint = WORK / str(CONFIG["out"]) / f"seed{seed}" / "checkpoint.pt"
        if checkpoint.is_file():
            checkpoint.unlink()
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())