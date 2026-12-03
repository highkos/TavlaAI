"""F8-14 -- acilis kitabi (adim 6, kitap yarisi).

Neden bu modul var: acilisin ilk birkac ply'inda pozisyon sayisi kucuktur ve
gnubg etiketleri **kesindir**; bu ply'larda agi calistirmak yerine dogrudan
tabloya bakmak hem daha hizli hem daha dogrudur. Kitap, skor duyarli korpustan
(:mod:`opening_corpus`) uretilir; her giris ``(tahta, sira, zar, skor baglami)``
anahtariyla en iyi hamleyi verir.

Gating sozlesmesi (prompt adim 6)::

    ply <  BOOK_PLIES      -> kitap
    BOOK_PLIES <= ply < N  -> acilis agi
    ply >= N               -> taban agi / arama

``N`` = :data:`opening_corpus.OPENING_PLIES` (10).
"""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Iterable, Sequence

import opening_corpus
import opening_plan

#: Kitap semasi surumu.
BOOK_VERSION = 1

#: Kitabin kapsadigi ply araligi: ``ply < BOOK_PLIES``.
BOOK_PLIES = 5

#: Varsayilan kitap dosyasi.
DEFAULT_BOOK = "ml/artifacts/opening_book_v2.json"


class OpeningBookError(RuntimeError):
    """Kitap yukleme/arama hatasi."""


def position_key(
    board: Sequence[int], turn: int, dice: Sequence[int], context: str
) -> tuple:
    """Kitap arama anahtari: tahta + sira + zar (sirali) + skor baglami."""
    return (
        tuple(int(v) for v in board),
        int(turn),
        tuple(sorted(int(d) for d in dice)),
        str(context),
    )


@dataclass(frozen=True)
class BookEntry:
    """Tek kitap girisi."""

    board: tuple[int, ...]
    turn: int
    dice: tuple[int, ...]
    context: str
    move: str
    equity: float
    plan: str
    opponent_plan: str
    ply: int
    best_index: int

    def to_dict(self) -> dict[str, Any]:
        return {
            "board": list(self.board),
            "turn": int(self.turn),
            "dice": list(self.dice),
            "context": self.context,
            "move": self.move,
            "equity": round(float(self.equity), 6),
            "plan": self.plan,
            "opponentPlan": self.opponent_plan,
            "ply": int(self.ply),
            "bestIndex": int(self.best_index),
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "BookEntry":
        return cls(
            board=tuple(int(v) for v in raw["board"]),
            turn=int(raw["turn"]),
            dice=tuple(int(d) for d in raw["dice"]),
            context=str(raw["context"]),
            move=str(raw["move"]),
            equity=float(raw["equity"]),
            plan=str(raw.get("plan", "racing")),
            opponent_plan=str(raw.get("opponentPlan", "racing")),
            ply=int(raw.get("ply", 0)),
            best_index=int(raw.get("bestIndex", 0)),
        )


class OpeningBook:
    """``(tahta, sira, zar, baglam) -> en iyi hamle`` tablosu."""

    def __init__(self, entries: Iterable[BookEntry] = ()) -> None:
        self._entries: dict[tuple, BookEntry] = {}
        for entry in entries:
            self._entries[
                position_key(entry.board, entry.turn, entry.dice, entry.context)
            ] = entry

    def __len__(self) -> int:
        return len(self._entries)

    def __contains__(self, key: object) -> bool:
        return key in self._entries

    @property
    def entries(self) -> tuple[BookEntry, ...]:
        return tuple(self._entries.values())

    def lookup(
        self,
        board: Sequence[int],
        turn: int,
        dice: Sequence[int],
        context: str,
    ) -> BookEntry | None:
        """Anahtar kitapta yoksa ``None`` (cagiran taban aga duser)."""
        return self._entries.get(position_key(board, turn, dice, context))

    def contexts(self) -> tuple[str, ...]:
        return tuple(sorted({e.context for e in self._entries.values()}))

    def plans(self) -> tuple[str, ...]:
        return tuple(sorted({e.plan for e in self._entries.values()}))

    # -- kalicilik -----------------------------------------------------

    def to_dict(self) -> dict[str, Any]:
        return {
            "version": BOOK_VERSION,
            "bookPlies": BOOK_PLIES,
            "openingPlies": opening_corpus.OPENING_PLIES,
            "count": len(self._entries),
            "entries": [e.to_dict() for e in self._entries.values()],
        }

    @classmethod
    def from_dict(cls, raw: dict[str, Any]) -> "OpeningBook":
        version = int(raw.get("version", 0))
        if version != BOOK_VERSION:
            raise OpeningBookError(
                "desteklenmeyen kitap surumu: %r (beklenen %d)" % (version, BOOK_VERSION)
            )
        return cls(BookEntry.from_dict(e) for e in raw.get("entries") or [])

    def save(self, path: str | Path) -> Path:
        out = Path(path)
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(json.dumps(self.to_dict(), indent=1), encoding="utf-8")
        return out

    @classmethod
    def load(cls, path: str | Path) -> "OpeningBook":
        raw = json.loads(Path(path).read_text(encoding="utf-8"))
        return cls.from_dict(raw)


def build_book(
    corpus: dict[str, Any], *, max_ply: int = BOOK_PLIES
) -> OpeningBook:
    """Skor duyarli korpustan kitap uretir.

    Yalnizca ``ply < max_ply`` ve **acilis** pozisyonlari alinir; her
    ``(pozisyon, baglam)`` icin en iyi hamle bir giris olur. Eslesmeyen hamlesi
    (``mappingFailures``) olan etiketler **dislanir**: kitap yanlis hamle
    oneremez.
    """
    entries: list[BookEntry] = []
    for position in corpus.get("positions") or []:
        if not position.get("opening", True):
            continue
        if int(position.get("ply", 0)) >= int(max_ply):
            continue
        for context, label in (position.get("labels") or {}).items():
            if label.get("mappingFailures"):
                continue
            move = label.get("bestMove")
            if not move:
                continue
            entries.append(
                BookEntry(
                    board=tuple(int(v) for v in position["board"]),
                    turn=int(position["turn"]),
                    dice=tuple(sorted(int(d) for d in position["dice"])),
                    context=str(context),
                    move=str(move),
                    equity=float(label.get("bestEquity", 0.0)),
                    plan=str(position.get("plan", "racing")),
                    opponent_plan=str(position.get("opponentPlan", "racing")),
                    ply=int(position.get("ply", 0)),
                    best_index=int(label.get("bestIndex", 0)),
                )
            )
    return OpeningBook(entries)


def book_coverage(book: OpeningBook, corpus: dict[str, Any]) -> dict[str, Any]:
    """Kitabin korpusu ne kadar kapsadigini raporlar (olcum icin)."""
    total = 0
    covered = 0
    by_context: dict[str, dict[str, int]] = {}
    for position in corpus.get("positions") or []:
        if not position.get("opening", True):
            continue
        if int(position.get("ply", 0)) >= BOOK_PLIES:
            continue
        for context in (position.get("labels") or {}):
            total += 1
            slot = by_context.setdefault(context, {"total": 0, "covered": 0})
            slot["total"] += 1
            hit = book.lookup(
                position["board"], int(position["turn"]), position["dice"], context
            )
            if hit is not None:
                covered += 1
                slot["covered"] += 1
    return {
        "bookPlies": BOOK_PLIES,
        "entries": len(book),
        "eligible": total,
        "covered": covered,
        "rate": (covered / total) if total else 0.0,
        "byContext": by_context,
    }


def plan_distribution(book: OpeningBook) -> dict[str, int]:
    """Kitaptaki plan dagilimi (plan basina giris sayisi)."""
    counts: dict[str, int] = {p: 0 for p in opening_plan.PLANS}
    for entry in book.entries:
        if entry.plan in counts:
            counts[entry.plan] += 1
    return counts
