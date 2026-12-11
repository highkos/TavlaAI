import json, os, sys
ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))
sys.path.insert(0, os.path.join(ROOT, "ml"))
sys.path.insert(0, os.path.join(ROOT, "ml", "runs", "f839"))
import gnubg_er, value_diag
from selfplay_shift import _balanced_sample, _load_corpus
corpus = _load_corpus(os.path.join(ROOT, "ml", "runs", "f840", "selfplay_eval.json"))
sample = _balanced_sample(corpus["cases"], 1000, 20261210, 0.14)
print("sample", len(sample))
print("names 398..406", [sample[i].get("name") for i in range(398, 407)])
ctl = json.load(open(os.path.join(ROOT, "ml/runs/f842/control_P2_bearoff.json"), encoding="utf-8"))
print("ctl perCase 398..406", ctl["perCase"]["policy"][398:407])
idx = [i for i, c in enumerate(sample) if c.get("name") == "sp-01951"][0]
print("sp-01951 idx", idx, "ctl loss", ctl["perCase"]["policy"][idx])
case = sample[idx]
sc = gnubg_er.OnnxScorer(os.path.join(ROOT, "ml/runs/f841/P2_dagger/model.onnx"))
sess = gnubg_er.GnubgSession(r"F:\Program Files (x86)\gnubg\gnubg-cli.exe", plies=2, timeout=120, persistent=True)
turn = int(case["turn"])
boards = [a["board"] for a in case["afterStates"]]
t2 = sess.eval_afterstates(boards, -turn)
eq = [-gnubg_er._equity_at(t, 2) for t in t2]
vecs = [gnubg_er.vectorize(a["board"], a["whiteOff"], a["blackOff"], perspective=turn) for a in case["afterStates"]]
lg = sc.logits(vecs)
ip = value_diag.argmax(lg)
bi = value_diag.argmax(eq)
print("eq", ["%.4f" % v for v in eq])
print("logits", ["%.4f" % v for v in lg])
print("best", bi, "model", ip, "loss %.4f" % (eq[bi] - eq[ip]))
sess.close()