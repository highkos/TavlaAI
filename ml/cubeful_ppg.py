"""Kup acik (cubeful) para oyunu ppg olcumu - F8-50.47.

``vs_gnubg.py`` kupsuz para oyunu oynar (docstring satir 7). Sampiyonluk kapisi
kup acik oyun ister (ROADMAP §5.1). Bu modul ayni eslestirilmis zar / renk
takasi tasarimini kup acik oyun icin kurar.

Kurallar
--------
* Para oyunu, kup acik, beaver yok (``set beaver 0``), Jacoby yok
  (``set jacoby off``).
* gnubg tarafi: 2-ply **cubeful** (hem hamle hem kup karari).
* Bizim tarafimiz: hamle ``vs_gnubg`` yollari (policy/value/search1/ensemble),
  kup karari ``ml/runs/cube/model.onnx`` (kup agi; ER 0.0001, ciftleme uyumu
  0.9966).

Olcum
-----
* **ppg** = oyun basina puan (kup degeri dahil).
* Eslestirilmis zar: her zar dizisi iki kez oynanir (biz beyaz, biz siyah).
* GA: oyun duzeyinde bootstrap.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import sys
from pathlib import Path
from typing import Any, Callable, Sequence

import numpy as np

HERE = Path(__file__).resolve().parent
REPO_ROOT = HERE.parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))
if str(REPO_ROOT) not in sys.path:
    sys.path.insert(0, str(REPO_ROOT))

import cube_er  # noqa: E402
import cube_net  # noqa: E402
import er_paths  # noqa: E402
import gnubg_er  # noqa: E402
import vs_gnubg  # noqa: E402
from tools import reference_gen as refgen  # noqa: E402

CUBE_PPG_VERSION = 1
DEFAULT_CUBE_NET = "ml/runs/cube/model.onnx"
DEFAULT_GAMES = 2000
#: Bizim kup kararlarimizi kim verir. ``net`` = kup agi (``--cube-net``),
#: ``gnubg`` = gnubg'nin kendi kup analizi. ``gnubg`` secildiginde iki taraf
#: da ayni kup danismanini kullanir; olculen sey **hamle** kalitesidir.
CUBE_ADVISORS = ("net", "gnubg")
DEFAULT_CUBE_ADVISOR = "net"
DEFAULT_MAX_PLIES = 200
#: Kupun ulasabilecegi ust sinir. Para oyununda teorik sinir yok; pratikte
#: 64'e kadar cikmaz. Sinir, sonsuz donguyu engeller.
MAX_CUBE = 64
BOOTSTRAP_RESAMPLES = 20000
BOOTSTRAP_SEED = 20261125


class CubePpgError(RuntimeError):
    """Kup acik ppg olcumu yapilamadi."""


# ----------------------------------------------------------------------
# gnubg: kup acik + cubeful kalici oturum
# ----------------------------------------------------------------------


def _parse_eval_cubeful(text: str) -> dict[str, float]:
    """``eval`` tablosunun **Cubeful** sutununu derinlik basina doner."""
    result: dict[str, float] = {}
    for match in gnubg_er._EVAL_RE.finditer(text):
        numbers = re.findall(gnubg_er._NUMBER, match.group("rest"))
        if len(numbers) < 7:
            continue
        result[gnubg_er._eval_key(match.group("label"))] = gnubg_er.parse_number(numbers[6])
    return result


def _parse_evals_cubeful(text: str) -> list[dict[str, float]]:
    blocks = text.split("The pip counts are:")[1:]
    return [_parse_eval_cubeful(block) for block in blocks]


class CubeGnubgSession(gnubg_er.GnubgSession):
    """``gnubg-cli``'yi **kup acik** ve **cubeful** modda calistirir.

    ``GnubgSession`` kupu kapatir (``set cube use off``); kup olcumu icin tam
    tersi gerekir. Ayrica beaver ve Jacoby kapatilir: olculen sey duz para
    oyunu (kup acik, marslar her zaman sayilir).
    """

    def __init__(
        self,
        exe: Path,
        *,
        plies: int = 2,
        timeout: int = 300,
        persistent: bool = True,
    ) -> None:
        super().__init__(exe, plies=plies, timeout=timeout, persistent=persistent)
        self.cube_value = 1
        self.cube_owner = 0

    def _cube_commands(self) -> list[str]:
        commands = ["set cube value %d" % int(self.cube_value)]
        if self.cube_owner == 0:
            commands.append("set cube centre")
        elif self.cube_owner > 0:
            commands.append("set cube owner 0")
        else:
            commands.append("set cube owner 1")
        return commands

    def _settings(self) -> list[str]:
        return [
            "set cube use on",
            "set beaver 0",
            "set jacoby off",
            "set evaluation chequerplay evaluation cubeful on",
            "set evaluation cubedecision evaluation cubeful on",
            "set evaluation cubedecision evaluation plies %d" % self.plies,
            "set evaluation chequerplay evaluation plies %d" % self.plies,
            "set cache 0",
            "set player 0 name gnubg",
            "set player 1 name MONSTER",
        ] + self._cube_commands()

    def _preamble(self) -> list[str]:
        return ["new game"] + self._settings()

    def cube_analysis(
        self, board: Sequence[int], turn: int, *, cube_value: int, cube_owner: int
    ) -> dict[str, Any]:
        """Pre-roll pozisyonun cubeful kup analizini doner."""
        self.cube_value = int(cube_value)
        self.cube_owner = int(cube_owner)
        self._start()
        commands = list(self._settings())
        commands.extend(self.load_board(board, turn))
        commands.append("show pipcount")
        commands.append("eval")
        commands.append("show pipcount")
        self._write(commands)
        text = self._read_blocks(2)
        cut = text.rfind(gnubg_er._PIP_MARKER)
        if cut < 0:  # pragma: no cover - savunma
            raise gnubg_er.GnubgError("sentinel pip satiri bulunamadi")
        text = text[:cut]
        self._verify_pips(text, board)
        return cube_er.parse_cube_analysis(text)

    def eval_afterstates_cubeful(
        self,
        boards: Sequence[Sequence[int]],
        turn: int,
        *,
        cube_value: int,
        cube_owner: int,
    ) -> list[dict[str, float]]:
        """Afterstate'lerin **cubeful** equity tablolarini doner."""
        if not boards:
            return []
        self.cube_value = int(cube_value)
        self.cube_owner = int(cube_owner)
        self._start()
        commands: list[str] = []
        for board in boards:
            commands.extend(self._settings())
            commands.extend(self.load_board(board, turn))
            commands.append("show pipcount")
            commands.append("eval")
        commands.append("show pipcount")
        self._write(commands)
        text = self._read_blocks(len(boards) + 1)
        cut = text.rfind(gnubg_er._PIP_MARKER)
        if cut < 0:  # pragma: no cover - savunma
            raise gnubg_er.GnubgError("sentinel pip satiri bulunamadi")
        text = text[:cut]
        pips = gnubg_er.parse_pipcounts(text)
        tables = _parse_evals_cubeful(text)
        if len(pips) != len(boards) or len(tables) != len(boards):
            raise gnubg_er.GnubgError(
                "toplu cubeful eval ciktisi eksik (pip %d, tablo %d, tahta %d)"
                % (len(pips), len(tables), len(boards))
            )
        for board, (monster_pips, gnubg_pips), table in zip(boards, pips, tables):
            expected_monster = gnubg_er.pip_count(board, -1)
            expected_gnubg = gnubg_er.pip_count(board, 1)
            if monster_pips != expected_monster or gnubg_pips != expected_gnubg:
                raise gnubg_er.GnubgError(
                    "tahta yuklenmedi (pip MONSTER %d/%d, gnubg %d/%d)"
                    % (monster_pips, expected_monster, gnubg_pips, expected_gnubg)
                )
            if not table:
                raise gnubg_er.GnubgError("cubeful eval ciktisi ayristirilamadi")
        return tables


# ----------------------------------------------------------------------
# Bizim kup agi
# ----------------------------------------------------------------------


class CubeNetScorer:
    """Kup agi (ONNX): iki cubeful equity — ``noDouble``, ``doubleTake``."""

    def __init__(self, model_path: Path, *, intra_op_threads: int | None = 1) -> None:
        import onnxruntime as ort  # noqa: PLC0415

        options = ort.SessionOptions()
        if intra_op_threads is not None:
            options.intra_op_num_threads = int(intra_op_threads)
            options.inter_op_num_threads = 1
        self.session = ort.InferenceSession(
            str(model_path), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.input_name = self.session.get_inputs()[0].name

    def equities(self, vector: Sequence[float]) -> list[float]:
        batch = np.asarray([vector], dtype=np.float32)
        result = self.session.run(None, {self.input_name: batch})[0]
        return [float(v) for v in np.asarray(result).reshape(-1)]


def _cube_vector(
    board: Sequence[int],
    turn: int,
    cube_value: int,
    cube_owner: int,
    white_off: int,
    black_off: int,
) -> list[float]:
    return gnubg_er.vectorize(
        board,
        int(white_off),
        int(black_off),
        cube_value=int(cube_value),
        cube_owner=int(cube_owner),
        match_length=0,
        white_score=0,
        black_score=0,
        is_crawford=False,
        perspective=int(turn),
    )


def _our_cube_double(
    scorer: CubeNetScorer,
    board: Sequence[int],
    turn: int,
    cube_value: int,
    cube_owner: int,
    white_off: int,
    black_off: int,
) -> bool:
    vector = _cube_vector(board, turn, cube_value, cube_owner, white_off, black_off)
    decision = cube_net.decide(scorer.equities(vector), cube_value=cube_net.NORMALIZED_CUBE)
    return bool(decision["shouldDouble"])


def _our_cube_take(
    scorer: CubeNetScorer,
    board: Sequence[int],
    doubler_turn: int,
    doubled_value: int,
    white_off: int,
    black_off: int,
) -> bool:
    """Rakip ciftledi: karar **teklif edenin** bakis acisindan ``doubleTake < 1``."""
    vector = _cube_vector(
        board, doubler_turn, doubled_value, doubler_turn, white_off, black_off
    )
    decision = cube_net.decide(scorer.equities(vector), cube_value=cube_net.NORMALIZED_CUBE)
    return bool(decision["shouldTake"])


def _gnubg_cube_double(
    session: CubeGnubgSession,
    board: Sequence[int],
    turn: int,
    cube_value: int,
    cube_owner: int,
) -> bool:
    analysis = session.cube_analysis(
        board, turn, cube_value=cube_value, cube_owner=cube_owner
    )
    return analysis["action"] == cube_er.ACTION_DOUBLE


def _gnubg_cube_take(
    session: CubeGnubgSession,
    board: Sequence[int],
    doubler_turn: int,
    doubled_value: int,
) -> bool:
    analysis = session.cube_analysis(
        board, doubler_turn, cube_value=doubled_value, cube_owner=doubler_turn
    )
    return float(analysis["doubleTake"]) < 1.0


# ----------------------------------------------------------------------
# Oyun dongusu
# ----------------------------------------------------------------------


def play_cubeful_game(
    *,
    dice_seq: Sequence[tuple[int, int]],
    our_side: int,
    our_choose: Callable[[dict[str, Any], int, int], int],
    gnubg_choose: Callable[[dict[str, Any], int, int], int],
    our_cube_double: Callable[..., bool],
    our_cube_take: Callable[..., bool],
    gnubg_cube_double: Callable[..., bool],
    gnubg_cube_take: Callable[..., bool],
    max_plies: int = DEFAULT_MAX_PLIES,
    allow_unfinished: bool = False,
) -> dict[str, Any]:
    """Tek bir **kup acik** para oyunu oynar; **bizim** bakisimizdan puan doner."""
    board = list(refgen.START_BOARD)
    white_off = black_off = 0
    turn = 1
    cube_value = 1
    cube_owner = 0
    plies = 0
    doubles = 0

    for ply in range(max_plies):
        if ply >= len(dice_seq):
            raise CubePpgError("zar dizisi bitti (max_plies cok kucuk)")

        can_double = cube_value < MAX_CUBE and (cube_owner == 0 or cube_owner == turn)
        if can_double:
            if turn == our_side:
                wants = our_cube_double(
                    board, turn, cube_value, cube_owner, white_off, black_off
                )
            else:
                wants = gnubg_cube_double(board, turn, cube_value, cube_owner)
            if wants:
                doubled = cube_value * 2
                if turn == our_side:
                    takes = gnubg_cube_take(board, turn, doubled)
                else:
                    takes = our_cube_take(board, turn, doubled, white_off, black_off)
                doubles += 1
                if not takes:
                    points = float(cube_value)
                    return {
                        "score": points if turn == our_side else -points,
                        "plies": plies,
                        "ourSide": int(our_side),
                        "finished": True,
                        "doubles": doubles,
                        "cubeValue": cube_value,
                    }
                cube_value = doubled
                cube_owner = turn

        dice = dice_seq[ply]
        case = vs_gnubg._case(board, turn, dice, white_off, black_off)
        if not case["afterStates"]:
            turn = -turn
            plies += 1
            continue

        chooser = our_choose if turn == our_side else gnubg_choose
        index = int(chooser(case, cube_value, cube_owner))
        chosen = case["afterStates"][index]
        board = list(chosen["board"])
        white_off = int(chosen["whiteOff"])
        black_off = int(chosen["blackOff"])
        plies += 1

        score = er_paths.terminal_equity(board, white_off, black_off, our_side)
        if score is not None:
            return {
                "score": float(score) * cube_value,
                "plies": plies,
                "ourSide": int(our_side),
                "finished": True,
                "doubles": doubles,
                "cubeValue": cube_value,
            }
        turn = -turn

    if allow_unfinished:
        return {
            "score": 0.0,
            "plies": plies,
            "ourSide": int(our_side),
            "finished": False,
            "doubles": doubles,
            "cubeValue": cube_value,
        }
    raise CubePpgError("oyun %d ply'de bitmedi" % max_plies)


def _our_chooser_cubeful(
    scorers: Sequence[gnubg_er.OnnxScorer], path: str
) -> Callable[[dict[str, Any], int, int], int]:
    base = vs_gnubg._our_chooser(scorers, path)
    return lambda case, cube_value, cube_owner: base(case)


def _gnubg_chooser_cubeful(
    session: CubeGnubgSession, plies: int
) -> Callable[[dict[str, Any], int, int], int]:
    def choose(case: dict[str, Any], cube_value: int, cube_owner: int) -> int:
        turn = int(case["turn"])
        boards = [a["board"] for a in case["afterStates"]]
        tables = session.eval_afterstates_cubeful(
            boards, -turn, cube_value=cube_value, cube_owner=cube_owner
        )
        equities = [-gnubg_er._equity_at(t, plies) for t in tables]
        return int(np.argmax(equities))

    return choose


def _play_pair(
    task: tuple[int, int],
    our_choose: Callable[[dict[str, Any], int, int], int],
    gnubg_choose: Callable[[dict[str, Any], int, int], int],
    our_cube_double: Callable[..., bool],
    our_cube_take: Callable[..., bool],
    gnubg_cube_double: Callable[..., bool],
    gnubg_cube_take: Callable[..., bool],
    max_plies: int,
) -> tuple[list[float], list[int], list[bool]]:
    pair, seed = task
    rng = np.random.default_rng([int(seed), int(pair)])
    dice_seq = vs_gnubg._dice_sequence(rng, max_plies)
    scores: list[float] = []
    plies: list[int] = []
    finished: list[bool] = []
    for our_side in (1, -1):
        result = play_cubeful_game(
            dice_seq=dice_seq,
            our_side=our_side,
            our_choose=our_choose,
            gnubg_choose=gnubg_choose,
            our_cube_double=our_cube_double,
            our_cube_take=our_cube_take,
            gnubg_cube_double=gnubg_cube_double,
            gnubg_cube_take=gnubg_cube_take,
            max_plies=max_plies,
            allow_unfinished=True,
        )
        scores.append(float(result["score"]))
        plies.append(int(result["plies"]))
        finished.append(bool(result["finished"]))
    return scores, plies, finished


_WORKER: dict[str, Any] = {}


def _cube_advisor_fns(
    advisor: str,
    session: CubeGnubgSession,
    cube_scorer: CubeNetScorer | None,
) -> tuple[Callable[..., bool], Callable[..., bool]]:
    """Bizim tarafin ``(ciftleme, kabul)`` karar fonksiyonlarini secer."""
    if advisor == "gnubg":
        return (
            lambda board, turn, cv, co, wo, bo: _gnubg_cube_double(
                session, board, turn, cv, co
            ),
            lambda board, turn, dv, wo, bo: _gnubg_cube_take(session, board, turn, dv),
        )
    if advisor == "net":
        if cube_scorer is None:
            raise CubePpgError("net danismani icin --cube-net gerekli")
        return (
            lambda board, turn, cv, co, wo, bo: _our_cube_double(
                cube_scorer, board, turn, cv, co, wo, bo
            ),
            lambda board, turn, dv, wo, bo: _our_cube_take(
                cube_scorer, board, turn, dv, wo, bo
            ),
        )
    raise CubePpgError("bilinmeyen kup danismani: %r" % (advisor,))


def _init_worker(
    model_paths: list[str],
    path: str,
    cube_net_path: str,
    cube_advisor: str,
    gnubg: str | None,
    gnubg_plies: int,
    max_plies: int,
) -> None:
    exe = Path(gnubg) if gnubg else gnubg_er.find_gnubg()
    session = CubeGnubgSession(exe, plies=gnubg_plies, timeout=300, persistent=True)
    scorers = [gnubg_er.OnnxScorer(Path(p), intra_op_threads=1) for p in model_paths]
    cube_scorer = (
        CubeNetScorer(Path(cube_net_path), intra_op_threads=1)
        if cube_advisor == "net"
        else None
    )
    our_cube_double, our_cube_take = _cube_advisor_fns(cube_advisor, session, cube_scorer)
    _WORKER.update(
        session=session,
        our_choose=_our_chooser_cubeful(scorers, path),
        gnubg_choose=_gnubg_chooser_cubeful(session, gnubg_plies),
        our_cube_double=our_cube_double,
        our_cube_take=our_cube_take,
        gnubg_cube_double=lambda board, turn, cv, co: _gnubg_cube_double(
            session, board, turn, cv, co
        ),
        gnubg_cube_take=lambda board, turn, dv: _gnubg_cube_take(session, board, turn, dv),
        max_plies=int(max_plies),
    )


def _worker_play_pair(task: tuple[int, int]) -> tuple[list[float], list[int], list[bool]]:
    return _play_pair(
        task,
        _WORKER["our_choose"],
        _WORKER["gnubg_choose"],
        _WORKER["our_cube_double"],
        _WORKER["our_cube_take"],
        _WORKER["gnubg_cube_double"],
        _WORKER["gnubg_cube_take"],
        _WORKER["max_plies"],
    )


def _checkpoint_key(
    model_path: Path,
    path: str,
    cube_net_path: Path,
    cube_advisor: str,
    gnubg_plies: int,
    seed: int,
    max_plies: int,
    models: Sequence[Path] = (),
) -> dict[str, Any]:
    key = {
        "checkpointVersion": vs_gnubg.CHECKPOINT_VERSION,
        "cubeful": True,
        "model": str(model_path),
        "path": str(path),
        "cubeAdvisor": str(cube_advisor),
        "cubeNet": str(cube_net_path) if cube_advisor == "net" else None,
        "gnubgPlies": int(gnubg_plies),
        "seed": int(seed),
        "maxPlies": int(max_plies),
    }
    extra = [str(p) for p in (models or ())]
    if len(extra) > 1:
        key["models"] = extra
    return key


def run_match(
    *,
    model_path: Path,
    games: int,
    path: str = "policy",
    cube_net_path: Path = Path(DEFAULT_CUBE_NET),
    cube_advisor: str = DEFAULT_CUBE_ADVISOR,
    gnubg: Path | None = None,
    gnubg_plies: int = 2,
    seed: int = 0,
    max_plies: int = DEFAULT_MAX_PLIES,
    workers: int = 1,
    progress: Callable[[str], None] | None = None,
    checkpoint: Path | None = None,
    restart: bool = False,
    ensemble: Sequence[Path] = (),
) -> dict[str, Any]:
    """``games`` oyun (yarisi her renkten) kup acik oynar ve ppg olcer."""
    if games < 2 or games % 2 != 0:
        raise CubePpgError("games cift ve >= 2 olmali (renk takasi icin)")
    if path not in vs_gnubg.OUR_PATHS:
        raise CubePpgError("yol %s olmali: %r" % (vs_gnubg.OUR_PATHS, path))
    if workers < 1:
        raise CubePpgError("workers >= 1 olmali")
    if cube_advisor not in CUBE_ADVISORS:
        raise CubePpgError("kup danismani %r olmali: %r" % (CUBE_ADVISORS, cube_advisor))

    model_paths = [Path(model_path)] + [Path(p) for p in ensemble]
    if path == "ensemble" and len(model_paths) < 2:
        raise CubePpgError("ensemble yolu en az iki model ister (--ensemble)")

    pairs = games // 2
    key = _checkpoint_key(
        Path(model_path), path, Path(cube_net_path), cube_advisor, gnubg_plies, seed,
        max_plies, models=model_paths,
    )
    done: dict[int, tuple[list[float], list[int], list[bool]]] = {}
    if checkpoint is not None:
        checkpoint = Path(checkpoint)
        checkpoint.parent.mkdir(parents=True, exist_ok=True)
        if restart and checkpoint.exists():
            checkpoint.unlink()
        done = vs_gnubg._load_checkpoint(checkpoint, key)
        for p in [p for p in done if p >= pairs]:
            del done[p]
    resumed = len(done)
    if progress and resumed:
        progress("denetim noktasindan devam: %d/%d cift hazir" % (resumed, pairs))

    tasks = [(pair, seed) for pair in range(pairs) if pair not in done]
    results: list[tuple[list[float], list[int], list[bool]] | None] = [None] * pairs
    for pair, value in done.items():
        results[pair] = value

    handle = checkpoint.open("a", encoding="utf-8") if checkpoint is not None else None
    try:
        if workers == 1:
            exe = Path(gnubg) if gnubg else gnubg_er.find_gnubg()
            session = CubeGnubgSession(exe, plies=gnubg_plies, timeout=300, persistent=True)
            scorers = [gnubg_er.OnnxScorer(p) for p in model_paths]
            cube_scorer = (
                CubeNetScorer(Path(cube_net_path)) if cube_advisor == "net" else None
            )
            our_choose = _our_chooser_cubeful(scorers, path)
            gnubg_choose = _gnubg_chooser_cubeful(session, gnubg_plies)
            our_cube_double, our_cube_take = _cube_advisor_fns(
                cube_advisor, session, cube_scorer
            )
            gnubg_cube_double = lambda board, turn, cv, co: _gnubg_cube_double(
                session, board, turn, cv, co
            )
            gnubg_cube_take = lambda board, turn, dv: _gnubg_cube_take(session, board, turn, dv)
            try:
                for index, task in enumerate(tasks, start=1):
                    result = _play_pair(
                        task, our_choose, gnubg_choose,
                        our_cube_double, our_cube_take,
                        gnubg_cube_double, gnubg_cube_take, max_plies,
                    )
                    results[task[0]] = result
                    if handle is not None:
                        vs_gnubg._append_checkpoint(handle, key, task[0], result)
                    if progress and index % 25 == 0:
                        done_scores = [s for r in results if r for s in r[0]]
                        progress(
                            "%d/%d cift, ppg %.4f"
                            % (resumed + index, pairs, float(np.mean(done_scores)))
                        )
            finally:
                session.close()
        else:
            import multiprocessing as mp  # noqa: PLC0415

            ctx = mp.get_context("spawn")
            with ctx.Pool(
                processes=workers,
                initializer=_init_worker,
                initargs=(
                    [str(p) for p in model_paths],
                    path,
                    str(cube_net_path),
                    cube_advisor,
                    str(gnubg) if gnubg else None,
                    gnubg_plies,
                    max_plies,
                ),
            ) as pool:
                for index, (task, result) in enumerate(
                    zip(tasks, pool.imap(_worker_play_pair, tasks)), start=1
                ):
                    results[task[0]] = result
                    if handle is not None:
                        vs_gnubg._append_checkpoint(handle, key, task[0], result)
                    if progress and index % 25 == 0:
                        done_scores = [s for r in results if r for s in r[0]]
                        progress(
                            "%d/%d cift, ppg %.4f"
                            % (resumed + index, pairs, float(np.mean(done_scores)))
                        )
    finally:
        if handle is not None:
            handle.close()

    missing = [i for i, r in enumerate(results) if r is None]
    if missing:
        raise CubePpgError("tamamlanmayan ciftler: %d adet" % len(missing))
    results = [r for r in results if r is not None]

    scores: list[float] = []
    pair_diffs: list[float] = []
    wins = 0
    plies_total = 0
    unfinished = 0
    for pair_scores, pair_plies, pair_finished in results:
        for score, plies, done in zip(pair_scores, pair_plies, pair_finished):
            scores.append(score)
            plies_total += plies
            if not done:
                unfinished += 1
            if score > 0:
                wins += 1
        pair_diffs.append(pair_scores[0] + pair_scores[1])

    arr = np.asarray(scores, dtype=np.float64)
    diffs = np.asarray(pair_diffs, dtype=np.float64)
    low, high = vs_gnubg._bootstrap_ci(arr, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED)
    dlow, dhigh = vs_gnubg._bootstrap_ci(diffs, BOOTSTRAP_RESAMPLES, BOOTSTRAP_SEED)
    return {
        "cubePpgVersion": CUBE_PPG_VERSION,
        "cubeful": True,
        "model": str(model_path),
        "models": [str(p) for p in model_paths],
        "path": path,
        "cubeAdvisor": cube_advisor,
        "cubeNet": str(cube_net_path) if cube_advisor == "net" else None,
        "gnubgPlies": int(gnubg_plies),
        "games": len(scores),
        "pairs": pairs,
        "workers": int(workers),
        "wins": wins,
        "winRate": wins / len(scores),
        "ppg": float(arr.mean()),
        "ppgCiLow": low,
        "ppgCiHigh": high,
        "ppgStdError": float(arr.std(ddof=1) / np.sqrt(arr.size)) if arr.size > 1 else float("nan"),
        "pairedDiffMean": float(diffs.mean()),
        "pairedDiffCiLow": dlow,
        "pairedDiffCiHigh": dhigh,
        "meanPlies": plies_total / len(scores),
        "unfinished": unfinished,
        "unfinishedRate": unfinished / len(scores),
        "seed": int(seed),
        "resumedPairs": int(resumed),
        "checkpoint": str(checkpoint) if checkpoint is not None else None,
    }


def build_markdown(report: dict[str, Any]) -> str:
    plies = int(report["gnubgPlies"])
    advisor = report.get("cubeAdvisor", "net")
    if advisor == "gnubg":
        cube_line = (
            "Bizim kup kararimiz da gnubg'nin kendi kup analizi; olculen sey "
            "**hamle** kalitesidir."
        )
    else:
        cube_line = "Bizim kup kararimiz kup agi (`%s`)." % report.get("cubeNet")
    lines = [
        "# Kup acik (cubeful) para oyunu - model vs gnubg %d-ply" % plies,
        "",
        "Kurallar: para oyunu, kup acik, beaver yok, Jacoby yok. gnubg tarafi",
        "%d-ply **cubeful** (hamle + kup karari). %s Eslestirilmis zar + renk" % (plies, cube_line),
        "takasi.",
        "",
        "| Olcum | Deger |",
        "|---|---|",
        "| Oyun | %d |" % report["games"],
        "| **ppg** | **%.4f** |" % report["ppg"],
        "| %%95 GA | [%.4f; %.4f] |" % (report["ppgCiLow"], report["ppgCiHigh"]),
        "| Standart hata | %.4f |" % report["ppgStdError"],
        "| Kazanma orani | %.4f |" % report["winRate"],
        "| Eslesmis fark | %.4f [%.4f; %.4f] |"
        % (report["pairedDiffMean"], report["pairedDiffCiLow"], report["pairedDiffCiHigh"]),
        "| Ortalama ply | %.2f |" % report["meanPlies"],
        "| Bitmeyen oyun | %d |" % report["unfinished"],
        "",
    ]
    return "\n".join(lines)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Kup acik (cubeful) ppg olcumu")
    parser.add_argument("--model", default=vs_gnubg.DEFAULT_MODEL)
    parser.add_argument("--ensemble", nargs="*", default=[])
    parser.add_argument("--path", choices=list(vs_gnubg.OUR_PATHS), default="policy")
    parser.add_argument("--cube-net", default=DEFAULT_CUBE_NET)
    parser.add_argument(
        "--cube-advisor",
        choices=list(CUBE_ADVISORS),
        default=DEFAULT_CUBE_ADVISOR,
        help="bizim kup kararlarimizi kim verir (net = kup agi, gnubg = gnubg analizi)",
    )
    parser.add_argument("--games", type=int, default=DEFAULT_GAMES)
    parser.add_argument("--gnubg", default=None)
    parser.add_argument("--gnubg-plies", type=int, default=2)
    parser.add_argument("--seed", type=int, default=0)
    parser.add_argument("--max-plies", type=int, default=DEFAULT_MAX_PLIES)
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--checkpoint", default=None)
    parser.add_argument("--restart", action="store_true")
    parser.add_argument("--out", default="ml/artifacts/cubeful_ppg.json")
    parser.add_argument("--markdown", default=None)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    report = run_match(
        model_path=Path(args.model),
        games=int(args.games),
        path=args.path,
        cube_net_path=Path(args.cube_net),
        cube_advisor=args.cube_advisor,
        gnubg=Path(args.gnubg) if args.gnubg else None,
        gnubg_plies=int(args.gnubg_plies),
        seed=int(args.seed),
        max_plies=int(args.max_plies),
        workers=int(args.workers),
        progress=lambda msg: print(msg, file=sys.stderr, flush=True),
        checkpoint=Path(args.checkpoint) if args.checkpoint else None,
        restart=bool(args.restart),
        ensemble=[Path(p) for p in args.ensemble],
    )
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    if args.markdown:
        md = Path(args.markdown)
        md.parent.mkdir(parents=True, exist_ok=True)
        md.write_text(build_markdown(report), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())