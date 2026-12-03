"""F8-14 -- skor duyarli acilis korpusu (adim 1 + 2).

Neden bu modul var: mevcut 100K korpusu **yalnizca para oyunu** ve **ply bilgisi
yok** (``ml/runs/capacity100k_rd/policy_100k_rd.npz`` anahtarlari: ``x/offsets/
best/y/dist/cand_equity/meta``). Bu yuzden promptun "mevcut 100K'dan ply < 10
pozisyonlari suz" adimi **uygulanamaz**; acilis pozisyonlari **sifirdan**
uretilmeli ve skor baglamiyla etiketlenmelidir. Bu modul tam olarak bunu yapar.

Skor duyarliligi **olculdu** (F8-14 on kontrolu): ayni pozisyon + ayni zarda
``new match 5`` + ``set score 4 4`` (DMP) en iyi hamleyi ``24/18 13/9`` yerine
``24/14`` yapiyor. Yani gnubg ``hint`` mac oyununda skora duyarlidir ve
``cube_er._preamble`` komut sirasi ``hint`` icin de calisir.

Tahta duzeni: proje tahtasi (``board[0]`` = Beyaz bar, ``board[25]`` = Siyah bar,
pozitif = Beyaz). Plan siniflandirmasi icin :mod:`opening_plan` kullanilir.
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any, Iterable, Sequence

import gnubg_er
import gnubg_hint
import opening_plan
import tools.reference_gen as refgen

#: Korpus surumu (JSON semasi).
CORPUS_VERSION = 1

#: Acilis tanimi: ``ply < OPENING_PLIES`` (prompt: N = 10).
OPENING_PLIES = 10

#: Varsayilan etiket derinligi. 2-ply, ``<= 2`` icin **yetkili** hakemdir (F7-04)
#: ve 100K korpusuyla ayni derinliktedir; boylece egitim hedefleri kiyaslanabilir.
DEFAULT_PLIES = 2

#: Her skor baglami icin en az pozisyon (prompt kisiti).
MIN_PER_CONTEXT = 100

#: Her plan icin en az pozisyon (prompt kisiti).
MIN_PER_PLAN = 50

#: ``purerace`` acilista **yapisal olarak imkansizdir**: temas kirilmasi icin
#: taslarin toplanmis olmasi gerekir. Bu yuzden plan basliginin tam kapsamasi
#: icin ``purerace`` dilimi daha ileri ply'lardan alinir ve ``opening=False``
#: olarak isaretlenir.
PURERACE_PLY_RANGE = (10, 40)


class OpeningCorpusError(RuntimeError):
    """Korpus uretimi basarisiz."""


# ----------------------------------------------------------------------
# Skor baglamlari
# ----------------------------------------------------------------------


@dataclass(frozen=True)
class ScoreContext:
    """Tek bir skor baglami (mac uzunlugu + skor + Crawford)."""

    name: str
    match_length: int
    white_score: int
    black_score: int
    is_crawford: bool = False

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "matchLength": int(self.match_length),
            "whiteScore": int(self.white_score),
            "blackScore": int(self.black_score),
            "isCrawfordGame": bool(self.is_crawford),
        }

    @property
    def is_money(self) -> bool:
        return self.match_length <= 0


#: Promptun istedigi alti baglam: para, 0-0, 2-2, 4-4 (DMP), Crawford, Crawford sonrasi.
SCORE_CONTEXTS: tuple[ScoreContext, ...] = (
    ScoreContext("money", 0, 0, 0, False),
    ScoreContext("m5_0_0", 5, 0, 0, False),
    ScoreContext("m5_2_2", 5, 2, 2, False),
    ScoreContext("m5_4_4", 5, 4, 4, False),
    ScoreContext("m5_crawford", 5, 4, 0, True),
    ScoreContext("m5_postcrawford", 5, 4, 1, False),
)

CONTEXT_BY_NAME: dict[str, ScoreContext] = {c.name: c for c in SCORE_CONTEXTS}


# ----------------------------------------------------------------------
# Skor duyarli hakem
# ----------------------------------------------------------------------


class ScoreAwareHintReferee(gnubg_hint.HintReferee):
    """``HintReferee`` + ``new match`` / ``set score`` / ``set crawford`` onsozu.

    ``gnubg_er.GnubgSession._preamble`` her zaman ``new game`` (para oyunu) yazar.
    Mac baglami icin bu onsoz degistirilmelidir; komut sirasi ``cube_er._preamble``
    ile aynidir ve ``hint`` uzerinde **olculerek** dogrulanmistir (F8-14).
    """

    def __init__(
        self,
        exe: Path,
        context: ScoreContext,
        *,
        plies: int = DEFAULT_PLIES,
        timeout: int = gnubg_hint.DEFAULT_HINT_TIMEOUT,
    ) -> None:
        super().__init__(exe, plies=plies, timeout=timeout)
        self.context = context

    def _preamble(self) -> list[str]:
        # ``_settings()`` ilk elemani ``set cube use off``; onu ``new match``ten
        # SONRA yazmak zorundayiz cunku ``new match`` kup ayarlarini sifirlar.
        settings = self.session._settings()
        commands = list(settings[1:])
        ctx = self.context
        if ctx.match_length > 0:
            commands.append("new match %d" % ctx.match_length)
            commands.append("set score %d %d" % (ctx.white_score, ctx.black_score))
            if ctx.is_crawford:
                commands.append("set crawford")
        else:
            commands.append("new game")
        commands.append("set cube use off")
        for level in range(self.plies):
            commands.append(
                "set evaluation movefilter %d %d %d 0 0.0"
                % (self.plies, level, gnubg_hint.WIDE_FILTER_ACCEPT)
            )
        return commands


# ----------------------------------------------------------------------
# Pozisyon uretimi
# ----------------------------------------------------------------------


@dataclass
class OpeningPosition:
    """Tek bir acilis pozisyonu (skordan bagimsiz)."""

    name: str
    game_id: int
    ply: int
    board: list[int]
    turn: int
    dice: list[int]
    white_off: int
    black_off: int
    plan: str
    opponent_plan: str
    pair_index: int
    opening: bool = True
    candidates: list[dict[str, Any]] = field(default_factory=list)
    labels: dict[str, dict[str, Any]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "name": self.name,
            "gameId": int(self.game_id),
            "ply": int(self.ply),
            "board": list(self.board),
            "turn": int(self.turn),
            "dice": list(self.dice),
            "whiteOff": int(self.white_off),
            "blackOff": int(self.black_off),
            "plan": self.plan,
            "opponentPlan": self.opponent_plan,
            "pairIndex": int(self.pair_index),
            "opening": bool(self.opening),
            "candidates": list(self.candidates),
            "labels": dict(self.labels),
        }


def _dice(rng: random.Random) -> list[int]:
    d1 = rng.randint(1, 6)
    d2 = rng.randint(1, 6)
    return [d1, d1, d1, d1] if d1 == d2 else [d1, d2]


def _position_key(board: Sequence[int], turn: int, dice: Sequence[int]) -> tuple:
    return (tuple(int(v) for v in board), int(turn), tuple(sorted(int(d) for d in dice)))


def generate_opening_positions(
    *,
    seed: int = 20260101,
    games: int = 400,
    max_ply: int = OPENING_PLIES,
    per_plan: int = MIN_PER_PLAN + 10,
    purerace: int = MIN_PER_PLAN + 10,
    max_afterstates: int = 12,
) -> list[OpeningPosition]:
    """Kendi kendine oynayarak acilis pozisyonlari toplar.

    Her oyun baslangic tahtasindan baslar ve ``max_ply`` ply'a kadar rastgele
    zarla oynanir. Toplanan pozisyonlar **plan bazinda katmanlanir**: her temas
    planindan en az ``per_plan`` adet alinir. ``purerace`` acilista olusamadigi
    icin ayri bir ``purerace`` dilimi daha ileri ply'lardan toplanir.
    """
    rng = random.Random(seed)
    buckets: dict[str, list[OpeningPosition]] = {p: [] for p in opening_plan.PLANS}
    seen: set[tuple] = set()
    counter = 0

    for game_id in range(games):
        board = list(refgen.START_BOARD)
        white_off = black_off = 0
        turn = 1 if rng.random() < 0.5 else -1

        for ply in range(max_ply):
            dice = _dice(rng)
            max_steps, states = refgen.legal_after_states(
                board, turn, dice, white_off, black_off
            )
            if max_steps == 0 or not states:
                turn = -turn
                continue

            if 2 <= len(states) <= max_afterstates:
                key = _position_key(board, turn, dice)
                if key not in seen:
                    seen.add(key)
                    player_plan, opp_plan = opening_plan.classify_pair(board, turn)
                    bucket = buckets[player_plan]
                    if len(bucket) < per_plan:
                        counter += 1
                        bucket.append(
                            OpeningPosition(
                                name="open-%05d" % counter,
                                game_id=game_id,
                                ply=ply,
                                board=list(board),
                                turn=turn,
                                dice=sorted(dice),
                                white_off=white_off,
                                black_off=black_off,
                                plan=player_plan,
                                opponent_plan=opp_plan,
                                pair_index=opening_plan.pair_index(player_plan, opp_plan),
                                opening=True,
                            )
                        )

            nb, white_off, black_off = rng.choice(sorted(states))
            board = list(nb)
            if white_off >= 15 or black_off >= 15:
                break
            turn = -turn

    # ``purerace`` dilimi: acilista imkansiz, daha ileri ply'lardan toplanir.
    if purerace > 0:
        buckets["purerace"] = _collect_purerace(
            rng, purerace, seen, counter, PURERACE_PLY_RANGE
        )

    out: list[OpeningPosition] = []
    for plan in opening_plan.PLANS:
        out.extend(buckets[plan])
    return out


def _collect_purerace(
    rng: random.Random,
    count: int,
    seen: set[tuple],
    counter: int,
    ply_range: tuple[int, int],
    *,
    games: int = 4000,
    max_afterstates: int = 12,
) -> list[OpeningPosition]:
    """Saf yaris pozisyonlari toplar (plan basliginin tam kapsamasi icin)."""
    out: list[OpeningPosition] = []
    lo, hi = ply_range
    for game_id in range(games):
        if len(out) >= count:
            break
        board = list(refgen.START_BOARD)
        white_off = black_off = 0
        turn = 1 if rng.random() < 0.5 else -1
        for ply in range(hi):
            dice = _dice(rng)
            max_steps, states = refgen.legal_after_states(
                board, turn, dice, white_off, black_off
            )
            if max_steps == 0 or not states:
                turn = -turn
                continue
            if ply >= lo and 2 <= len(states) <= max_afterstates:
                key = _position_key(board, turn, dice)
                if key not in seen and opening_plan.classify(board, turn) == "purerace":
                    seen.add(key)
                    counter += 1
                    player_plan, opp_plan = opening_plan.classify_pair(board, turn)
                    out.append(
                        OpeningPosition(
                            name="race-%05d" % counter,
                            game_id=game_id,
                            ply=ply,
                            board=list(board),
                            turn=turn,
                            dice=sorted(dice),
                            white_off=white_off,
                            black_off=black_off,
                            plan=player_plan,
                            opponent_plan=opp_plan,
                            pair_index=opening_plan.PURERACE_PAIR,
                            opening=False,
                        )
                    )
                    if len(out) >= count:
                        return out
            nb, white_off, black_off = rng.choice(sorted(states))
            board = list(nb)
            if white_off >= 15 or black_off >= 15:
                break
            turn = -turn
    return out


# ----------------------------------------------------------------------
# Etiketleme
# ----------------------------------------------------------------------


def _candidate_afterstates(
    position: OpeningPosition,
) -> tuple[list[dict[str, Any]], dict[tuple, int]]:
    """Pozisyonun yasal afterstate'lerini ve kimlik indeksini doner."""
    _max_steps, states = refgen.legal_after_states(
        position.board,
        position.turn,
        position.dice,
        position.white_off,
        position.black_off,
    )
    candidates: list[dict[str, Any]] = []
    index: dict[tuple, int] = {}
    for nb, wo, bo in sorted(states):
        key = gnubg_hint.afterstate_key(nb, wo, bo)
        index[key] = len(candidates)
        candidates.append(
            {
                "board": [int(v) for v in nb],
                "whiteOff": int(wo),
                "blackOff": int(bo),
            }
        )
    return candidates, index


def label_position(
    referee: ScoreAwareHintReferee, position: OpeningPosition
) -> dict[str, Any]:
    """Tek pozisyonu tek skor baglaminda etiketler.

    ``hint`` listesindeki her hamle yasal afterstate'e eslestirilir; eslesmeyen
    hamle **sessizce atlanmaz** (``mappingFailures`` altina yazilir ve cagiran
    taraf etiketi gecersiz sayar).
    """
    hints, _text = referee.hint(position.board, position.turn, position.dice)
    candidates, index = _candidate_afterstates(position)
    # Aday listesi skordan bagimsizdir; ilk baglamda bir kez yazilir ve
    # ``train_opening_v2.build_dataset`` tarafindan okunur.
    if not position.candidates:
        position.candidates = candidates

    equities: list[float | None] = [None] * len(candidates)
    moves: list[str | None] = [None] * len(candidates)
    failures: list[dict[str, str]] = []
    for hint in hints:
        try:
            nb, wo, bo = gnubg_hint.apply_move(
                position.board,
                position.turn,
                hint.move,
                position.white_off,
                position.black_off,
            )
        except gnubg_hint.HintMappingError as exc:
            failures.append({"move": hint.move, "reason": str(exc)})
            continue
        key = gnubg_hint.afterstate_key(nb, wo, bo)
        if key not in index:
            failures.append({"move": hint.move, "reason": "afterstate kumede yok"})
            continue
        slot = index[key]
        equities[slot] = float(hint.equity)
        moves[slot] = hint.move

    known = [(i, e) for i, e in enumerate(equities) if e is not None]
    if not known:
        raise OpeningCorpusError(
            "%s/%s: hicbir hint hamlesi afterstate'e eslesmedi"
            % (position.name, referee.context.name)
        )
    best_index = max(known, key=lambda pair: pair[1])[0]
    return {
        "equities": [None if e is None else round(e, 6) for e in equities],
        "moves": moves,
        "bestIndex": int(best_index),
        "bestMove": moves[best_index],
        "bestEquity": round(float(equities[best_index]), 6),
        "hintCount": len(hints),
        "mappingFailures": failures,
    }


def label_corpus(
    positions: Sequence[OpeningPosition],
    *,
    exe: Path,
    contexts: Sequence[ScoreContext] = SCORE_CONTEXTS,
    plies: int = DEFAULT_PLIES,
    progress: Any = None,
) -> None:
    """Tum pozisyonlari tum skor baglamlarinda **yerinde** etiketler."""
    for ctx in contexts:
        referee = ScoreAwareHintReferee(exe, ctx, plies=plies)
        for i, position in enumerate(positions):
            position.labels[ctx.name] = label_position(referee, position)
            if progress is not None and (i + 1) % 25 == 0:
                progress(ctx.name, i + 1, len(positions))


# ----------------------------------------------------------------------
# Korpus kurulumu
# ----------------------------------------------------------------------


def build_opening_corpus(
    *,
    exe: Path,
    seed: int = 20260101,
    games: int = 400,
    plies: int = DEFAULT_PLIES,
    contexts: Sequence[ScoreContext] = SCORE_CONTEXTS,
    per_plan: int = MIN_PER_PLAN + 10,
    purerace: int = MIN_PER_PLAN + 10,
    limit: int | None = None,
    progress: Any = None,
) -> dict[str, Any]:
    """Acilis korpusunu uretir ve etiketler (JSON'a hazir sozluk doner)."""
    positions = generate_opening_positions(
        seed=seed, games=games, per_plan=per_plan, purerace=purerace
    )
    if limit is not None:
        positions = positions[: int(limit)]
    if not positions:
        raise OpeningCorpusError("pozisyon uretilemedi")

    label_corpus(positions, exe=exe, contexts=contexts, plies=plies, progress=progress)

    plan_counts: dict[str, int] = {p: 0 for p in opening_plan.PLANS}
    for position in positions:
        plan_counts[position.plan] += 1

    return {
        "version": CORPUS_VERSION,
        "openingPlies": OPENING_PLIES,
        "labelPlies": int(plies),
        "seed": int(seed),
        "contexts": [c.to_dict() for c in contexts],
        "plans": list(opening_plan.PLANS),
        "planCounts": plan_counts,
        "positionCount": len(positions),
        "labelCount": len(positions) * len(contexts),
        "positions": [p.to_dict() for p in positions],
    }


def check_corpus(
    corpus: dict[str, Any],
    *,
    min_per_context: int = MIN_PER_CONTEXT,
    min_per_plan: int = MIN_PER_PLAN,
) -> list[str]:
    """Korpusun prompt kisitlarini saglayip saglamadigini denetler.

    Esikler parametrelestirilmistir; birim testleri kucuk sentetik korpuslarla
    **yapisal** denetimleri dogrulayabilir.
    """
    problems: list[str] = []
    positions = corpus.get("positions") or []
    if not positions:
        return ["korpus bos"]

    contexts = [c["name"] for c in corpus.get("contexts") or []]
    for name in contexts:
        n = sum(1 for p in positions if name in (p.get("labels") or {}))
        if n < min_per_context:
            problems.append(
                "baglam %s: %d pozisyon (< %d)" % (name, n, min_per_context)
            )

    counts: dict[str, int] = {p: 0 for p in opening_plan.PLANS}
    for p in positions:
        plan = p.get("plan")
        if plan in counts:
            counts[plan] += 1
    for plan, n in counts.items():
        if n < min_per_plan:
            problems.append("plan %s: %d pozisyon (< %d)" % (plan, n, min_per_plan))

    for p in positions:
        for name, label in (p.get("labels") or {}).items():
            if label.get("mappingFailures"):
                problems.append(
                    "%s/%s: %d eslesmeyen hamle"
                    % (p.get("name"), name, len(label["mappingFailures"]))
                )
    return problems


# ----------------------------------------------------------------------
# CLI
# ----------------------------------------------------------------------


def main(argv: Sequence[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="F8-14 acilis korpusu uret/etiketle")
    parser.add_argument("--out", default="ml/artifacts/opening_corpus_v2.json")
    parser.add_argument("--seed", type=int, default=20260101)
    parser.add_argument("--games", type=int, default=400)
    parser.add_argument("--plies", type=int, default=DEFAULT_PLIES)
    parser.add_argument("--per-plan", type=int, default=MIN_PER_PLAN + 10)
    parser.add_argument("--purerace", type=int, default=MIN_PER_PLAN + 10)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--gnubg", default=None)
    args = parser.parse_args(argv)

    exe = gnubg_er.find_gnubg(args.gnubg)
    if exe is None:
        print("gnubg-cli bulunamadi", file=sys.stderr)
        return 2

    def _progress(ctx: str, done: int, total: int) -> None:
        print("  %-16s %d/%d" % (ctx, done, total), flush=True)

    corpus = build_opening_corpus(
        exe=exe,
        seed=args.seed,
        games=args.games,
        plies=args.plies,
        per_plan=args.per_plan,
        purerace=args.purerace,
        limit=args.limit,
        progress=_progress,
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(corpus, indent=1, sort_keys=False), encoding="utf-8")
    print("yazildi: %s (%d pozisyon, %d etiket)" % (out, corpus["positionCount"], corpus["labelCount"]))
    problems = check_corpus(corpus)
    for problem in problems:
        print("UYARI: %s" % problem)
    return 0 if not problems else 1


if __name__ == "__main__":
    raise SystemExit(main())
