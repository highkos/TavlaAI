"""F8-14 -- acilis kapisi (adim 6/7).

Acilista hangi karar kaynaginin kullanilacagini belirler::

    ply <  BOOK_PLIES            -> "book"   (kesin tablo)
    BOOK_PLIES <= ply < N        -> "net"    (acilis agi)
    ply >= N                     -> "base"   (taban agi / arama)

``N`` = :data:`opening_corpus.OPENING_PLIES` (10). Kapi **saf** bir yonlendirme
katmanidir: kitap aramasi ve ag skorlamasi disaridan enjekte edilir, boylece
ONNX/gnubg olmadan da test edilebilir.

Neden gating: acilisin ilk ply'larinda pozisyon sayisi kucuk ve etiketler
kesindir; agin yaklasik degerlendirmesi orada gereksiz risk alir. 5-10 arasi
ply'da ise pozisyon cesitliligi patlar, tablo yetmez -- ag devralir.
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Callable, Protocol, Sequence

import opening_book
import opening_corpus
import opening_plan

#: Karar kaynaklari.
SOURCES = ("book", "net", "base")

#: Acilis aginin kapsadigi ust sinir (dahil degil).
OPENING_PLIES = opening_corpus.OPENING_PLIES


class OpeningGateError(RuntimeError):
    """Kapi yapilandirma/karar hatasi."""


class CandidateScorer(Protocol):
    """Aday vektorlerini politika logit'ine ceviren enjekte edilebilir skorlayici."""

    def logits(self, vectors: Sequence[Sequence[float]]) -> list[float]: ...


@dataclass(frozen=True)
class GateDecision:
    """Kapinin karari."""

    source: str
    ply: int
    plan: str
    opponent_plan: str
    move: str | None = None
    equity: float | None = None
    best_index: int | None = None
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return {
            "source": self.source,
            "ply": int(self.ply),
            "plan": self.plan,
            "opponentPlan": self.opponent_plan,
            "move": self.move,
            "equity": None if self.equity is None else round(float(self.equity), 6),
            "bestIndex": self.best_index,
            "reason": self.reason,
        }


def route(ply: int, *, book_plies: int = opening_book.BOOK_PLIES,
          opening_plies: int = OPENING_PLIES) -> str:
    """Ply'a gore karar kaynagini dondurur (``book``/``net``/``base``)."""
    if ply < 0:
        raise OpeningGateError("ply >= 0 olmali")
    if book_plies < 0 or opening_plies <= book_plies:
        raise OpeningGateError(
            "0 <= book_plies < opening_plies olmali (%r, %r)"
            % (book_plies, opening_plies)
        )
    if ply < book_plies:
        return "book"
    if ply < opening_plies:
        return "net"
    return "base"


class OpeningGate:
    """Kitap + acilis agi + taban agi arasinda yonlendirme yapar."""

    def __init__(
        self,
        book: opening_book.OpeningBook | None = None,
        scorer: CandidateScorer | None = None,
        *,
        book_plies: int = opening_book.BOOK_PLIES,
        opening_plies: int = OPENING_PLIES,
        vectorize: Callable[..., Sequence[float]] | None = None,
    ) -> None:
        if book_plies < 0 or opening_plies <= book_plies:
            raise OpeningGateError(
                "0 <= book_plies < opening_plies olmali (%r, %r)"
                % (book_plies, opening_plies)
            )
        self.book = book
        self.scorer = scorer
        self.book_plies = int(book_plies)
        self.opening_plies = int(opening_plies)
        self._vectorize = vectorize

    def route(self, ply: int) -> str:
        return route(ply, book_plies=self.book_plies, opening_plies=self.opening_plies)

    def decide(
        self,
        board: Sequence[int],
        turn: int,
        dice: Sequence[int],
        context: str,
        ply: int,
        *,
        candidates: Sequence[Sequence[float]] | None = None,
        moves: Sequence[str] | None = None,
        equities: Sequence[float] | None = None,
    ) -> GateDecision:
        """Tek pozisyon icin karar uretir.

        ``candidates``/``moves``/``equities`` yalnizca ``net`` yolunda gerekir;
        ``book`` yolunda kitap yeterlidir, ``base`` yolunda hicbiri kullanilmaz
        (cagiran taban aga/aramaya duser).
        """
        plan, opponent_plan = opening_plan.classify_pair(board, turn)
        source = self.route(ply)

        if source == "book":
            if self.book is None:
                return GateDecision(
                    source="base", ply=ply, plan=plan, opponent_plan=opponent_plan,
                    reason="kitap yuklu degil",
                )
            hit = self.book.lookup(board, turn, dice, context)
            if hit is None:
                return GateDecision(
                    source="base", ply=ply, plan=plan, opponent_plan=opponent_plan,
                    reason="anahtar kitapta yok",
                )
            return GateDecision(
                source="book", ply=ply, plan=plan, opponent_plan=opponent_plan,
                move=hit.move, equity=hit.equity, best_index=hit.best_index,
                reason="kitap isabeti",
            )

        if source == "net":
            if self.scorer is None or not candidates:
                return GateDecision(
                    source="base", ply=ply, plan=plan, opponent_plan=opponent_plan,
                    reason="skorlayici veya aday yok",
                )
            logits = list(self.scorer.logits(candidates))
            if len(logits) != len(candidates):
                raise OpeningGateError(
                    "skorlayici %d aday icin %d logit dondurdu"
                    % (len(candidates), len(logits))
                )
            best = max(range(len(logits)), key=lambda i: logits[i])
            move = moves[best] if moves is not None and best < len(moves) else None
            equity = (
                float(equities[best])
                if equities is not None and best < len(equities)
                else None
            )
            return GateDecision(
                source="net", ply=ply, plan=plan, opponent_plan=opponent_plan,
                move=move, equity=equity, best_index=best,
                reason="acilis agi",
            )

        return GateDecision(
            source="base", ply=ply, plan=plan, opponent_plan=opponent_plan,
            reason="acilis disi",
        )

    def to_dict(self) -> dict[str, Any]:
        return {
            "bookPlies": self.book_plies,
            "openingPlies": self.opening_plies,
            "hasBook": self.book is not None,
            "bookEntries": len(self.book) if self.book is not None else 0,
            "hasScorer": self.scorer is not None,
        }


def source_histogram(decisions: Sequence[GateDecision]) -> dict[str, int]:
    """Karar kaynaklarinin dagilimi (olcum/rapor icin)."""
    counts = {name: 0 for name in SOURCES}
    for decision in decisions:
        counts[decision.source] = counts.get(decision.source, 0) + 1
    return counts


def plan_histogram(decisions: Sequence[GateDecision]) -> dict[str, int]:
    """Plan dagilimi (olcum/rapor icin)."""
    counts = {name: 0 for name in opening_plan.PLANS}
    for decision in decisions:
        counts[decision.plan] = counts.get(decision.plan, 0) + 1
    return counts
