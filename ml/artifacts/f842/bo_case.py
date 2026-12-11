import json, sys
sys.path.insert(0, "ml")
sys.path.insert(0, "ml/runs/f839")
from selfplay_shift import _balanced_sample, _load_corpus
import gnubg_er

corpus = _load_corpus("ml/runs/f840/selfplay_eval.json")
cases = _balanced_sample(corpus["cases"], 1000, 20261210, 0.14)
want = {"sp-01949", "sp-01951", "sp-01721"}
sel = [c for c in cases if c["name"] in want]
print("bulunan", [c["name"] for c in sel])

exe = r"F:\Program Files (x86)\gnubg\gnubg-cli.exe"
with gnubg_er.GnubgSession(exe, plies=2, timeout=120) as s:
    for c in sel:
        boards = [a["board"] for a in c["afterStates"]]
        tables = s.eval_afterstates(boards, c["turn"])
        eqs = [gnubg_er._equity_at(t, 2) for t in tables]
        best = max(range(len(eqs)), key=lambda i: eqs[i])
        print("%s  aday %d  en iyi #%d eq %+.4f  aralik [%+.4f, %+.4f]" % (
            c["name"], len(eqs), best, eqs[best], min(eqs), max(eqs)))
        order = sorted(range(len(eqs)), key=lambda i: -eqs[i])[:4]
        print("   ilk 4: %s" % ["#%d %+.4f" % (i, eqs[i]) for i in order])