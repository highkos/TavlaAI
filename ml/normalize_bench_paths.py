"""Defterdeki mutlak model yollarini depo-goreli POSIX bicime indirger.

Yalnizca **gosterim** duzeltmesi: olculen degerlere dokunulmaz. Amac, defterin
baska bir makinede/calisma dizininde de ayni anahtarlari uretmesi.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

ML_DIR = Path(__file__).resolve().parent
REPO = ML_DIR.parent
sys.path.insert(0, str(ML_DIR))

import benchmarks as B  # noqa: E402


canon = B.canon_model_path


def main() -> int:
    records = B.load_benchmarks(B.BENCH_JSON_PATH)
    changed = 0
    for rec in records:
        model = rec.get("model") or {}
        raw = str(model.get("path", ""))
        new = canon(raw)
        if new == raw:
            continue
        model["path"] = new
        parts = str(rec.get("recordId", "")).split("|")
        if parts and parts[0] == raw:
            parts[0] = new
            rec["recordId"] = "|".join(parts)
        changed += 1
    if not changed:
        print("degisiklik yok")
        return 0
    with open(B.BENCH_JSON_PATH, "w", encoding="utf-8", newline="\n") as handle:
        json.dump({"benchVersion": B.BENCH_VERSION, "records": records}, handle, ensure_ascii=False, indent=1)
        handle.write("\n")
    B.write_bench_markdown(records, B.BENCH_MD_PATH)
    print("%d kayit normalize edildi" % changed)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())