"""F8-48.5: eval_v4 sizinti denetimi (vektor parmak izi).

`reference_corpus_v3.json` `leakFilter` blogu `trainingHashes: 0` diyor, yani
sizinti filtresi v3'e hic uygulanmamis. `eval_v4` v3'ten turetildigi icin
egitim korpusundaki pozisyonlari icerebilir -- bu ER'yi iyimser gosterir.

Egitim npz'si tahtalari degil 221'lik vektorleri sakliyor, yani tahta
hash'i ile karsilastirma yapilamaz. Bunun yerine vektor parmak izi
kullanilir: her satirin `x @ P mod 2^64` degeri (P sabit asal vektor).

Kullanim:
    python ml/artifacts/f848/leakcheck.py
"""
import json
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(HERE)))
sys.path.insert(0, os.path.join(ROOT, "ml"))

import numpy as np  # noqa: E402
from gnubg_er import vectorize  # noqa: E402

TRAIN = os.path.join(ROOT, "ml", "runs", "f843", "all_dagger3c.npz")
EVAL = os.path.join(ROOT, "ml", "artifacts", "f847", "eval_v4.json")
CHUNK = 200000
MASK = (1 << 64) - 1


def primes(n):
    out = []
    cand = 2
    while len(out) < n:
        if all(cand % p for p in out if p * p <= cand):
            out.append(cand)
        cand += 1
    return np.array(out, dtype=np.uint64)


def fingerprint(block, pv):
    q = np.rint(np.asarray(block, dtype=np.float64) * 1e6).astype(np.int64)
    return (q.astype(np.uint64) * pv).sum(axis=1) & np.uint64(MASK)


def main():
    data = np.load(TRAIN, allow_pickle=True)
    x = data["x"]
    print("egitim x:", x.shape, x.dtype)
    pv = primes(x.shape[1])

    train = set()
    for start in range(0, x.shape[0], CHUNK):
        block = x[start:start + CHUNK]
        train.update(fingerprint(block, pv).tolist())
    print("egitim parmak izi:", len(train))

    corpus = json.load(open(EVAL, encoding="utf-8"))
    cases = corpus["cases"]
    vecs = []
    for c in cases:
        vecs.append(vectorize(list(c["board"]), int(c["whiteOff"]), int(c["blackOff"]),
                              perspective=int(c["turn"])))
    fp = fingerprint(np.array(vecs), pv)

    hits = [cases[i]["name"] for i, h in enumerate(fp.tolist()) if h in train]
    print("eval_v4 vaka: %d, sizinti: %d (%.2f%%)" % (
        len(cases), len(hits), 100.0 * len(hits) / len(cases)))
    if hits:
        print("ilk 10:", hits[:10])

    out = {
        "trainPositions": int(x.shape[0]),
        "trainFingerprints": len(train),
        "evalCases": len(cases),
        "leakCount": len(hits),
        "leakShare": len(hits) / len(cases),
        "leakNames": hits,
        "method": "x @ primes mod 2^64, 1e-6 yuvarlama",
    }
    json.dump(out, open(os.path.join(HERE, "leakcheck.json"), "w", encoding="utf-8"),
              indent=2, sort_keys=True)
    print("yazildi leakcheck.json")


if __name__ == "__main__":
    main()