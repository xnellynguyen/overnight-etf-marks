"""Explainable as-of marks for overnight ETF risk, not an execution model."""
from bisect import bisect_right
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta, timezone
from enum import Enum
from math import isfinite

MINUTE = timedelta(minutes=1)


class Source(str, Enum):
    DIRECT = "direct"
    SIBLING = "sibling"
    UNAVAILABLE = "unavailable"


@dataclass(frozen=True)
class Mark:
    symbol: str
    as_of: datetime
    method: Source
    reason: str
    price: float | None = None
    source_symbol: str | None = None
    source_at: datetime | None = None
    source_age: timedelta | None = None
    target_anchor_at: datetime | None = None
    sibling_anchor_at: datetime | None = None
    # A bar or derived mark does not tell us spread, depth or fillability.
    execution_status: str = "not_evaluated"


def canonical(t: datetime) -> datetime:
    """Keep exchange-local naive times, or put aware timestamps on a UTC clock."""
    return t.astimezone(timezone.utc) if t.utcoffset() is not None else t


class PriceHistory:
    """Immutable index of completed-bar marks on a single timestamp clock."""

    def __init__(self, prices: Mapping[datetime, float]):
        rows = [(canonical(t), price) for t, price in prices.items()]
        if len({t.tzinfo is not None for t, _ in rows}) > 1:
            raise ValueError("Do not mix naive and timezone-aware timestamps")
        if any(not isfinite(p) or p <= 0 for _, p in rows):
            raise ValueError("Marks must be finite and positive")
        rows.sort()
        self._times = tuple(t for t, _ in rows)
        if len(set(self._times)) != len(self._times):
            raise ValueError("Duplicate timestamp")
        self._prices = tuple(p for _, p in rows)
        self._aware = self._times[0].tzinfo is not None if rows else None

    def latest(self, at: datetime, session_open: datetime) -> tuple[datetime,float] | None:
        at, session_open = canonical(at), canonical(session_open)
        aware = at.tzinfo is not None
        if (session_open.tzinfo is not None) != aware or (
                self._aware is not None and self._aware != aware):
            raise ValueError("Price history and query must use the same timestamp clock")
        if session_open > at:
            raise ValueError("Session opens after the requested mark time")
        i = bisect_right(self._times, at) - 1
        return (self._times[i], self._prices[i]) if i >= 0 and self._times[i] > session_open else None


class MarkResolver:
    def __init__(self, tapes: Mapping[str,PriceHistory], siblings: Mapping[str,str],
                 own_max_age: timedelta = 2*MINUTE, sibling_max_age: timedelta = MINUTE):
        if min(own_max_age, sibling_max_age) < timedelta(0):
            raise ValueError("Freshness limits must be nonnegative")
        if any(s == p for s, p in siblings.items()):
            raise ValueError("An ETF cannot be its own fallback")
        self._tapes = dict(tapes)
        self._siblings = dict(siblings)
        self._own_age = own_max_age
        self._sibling_age = sibling_max_age

    def resolve(self, symbol: str, as_of: datetime, session_open: datetime) -> Mark:
        """Select a risk mark using completed bars visible at or before as_of.

        The session boundary is exclusive: at 21:00 there is no completed
        21:00–21:01 bar. No prior-session trade can qualify as an anchor.
        """
        as_of, session_open = canonical(as_of), canonical(session_open)
        if (as_of.tzinfo is None) != (session_open.tzinfo is None) or session_open > as_of:
            raise ValueError("Invalid session clock or boundary")
        def unavailable(reason, target_at=None):
            return Mark(symbol,as_of,Source.UNAVAILABLE,reason,target_anchor_at=target_at)

        tape = self._tapes.get(symbol)
        own = tape.latest(as_of,session_open) if tape is not None else None
        if own is None:
            return unavailable("NO_CURRENT_SESSION_ETF_ANCHOR")
        last, last_price = own
        if as_of-last <= self._own_age:
            return Mark(symbol,as_of,Source.DIRECT,"FRESH_ETF_BAR",last_price,symbol,last,as_of-last)

        sibling = self._siblings.get(symbol)
        ref_tape = self._tapes.get(sibling) if sibling is not None else None
        if ref_tape is None:
            return unavailable("NO_CONFIGURED_SIBLING_TAPE",last)
        anchor = ref_tape.latest(last,session_open)
        if anchor is None or last-anchor[0] > self._sibling_age:
            return unavailable("NO_FRESH_SIBLING_ANCHOR",last)
        recent = ref_tape.latest(as_of,session_open)
        if recent is None or as_of-recent[0] > self._sibling_age or recent[0] <= anchor[0]:
            return unavailable("NO_FRESH_SIBLING_UPDATE",last)
        observed, price = recent
        estimate = last_price * price / anchor[1]
        if not isfinite(estimate) or estimate <= 0:
            return unavailable("INVALID_LINKED_PRICE",last)
        return Mark(symbol,as_of,Source.SIBLING,"STALE_ETF_LINKED_TO_SIBLING",estimate,
                    sibling,observed,as_of-observed,last,anchor[0])
