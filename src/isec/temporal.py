"""Temporal expressions → date intervals (earliest, latest) so imprecision is explicit."""
from __future__ import annotations

import calendar
import re
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Optional

MONTHS = {m: i for i, m in enumerate(
    "enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split(), 1)}
MONTHS["setiembre"] = 9
_M = "|".join(MONTHS)
WORD_NUM = {"un": 1, "una": 1, "uno": 1, "dos": 2, "tres": 3, "cuatro": 4, "cinco": 5, "seis": 6, "siete": 7,
            "ocho": 8, "nueve": 9, "diez": 10, "once": 11, "doce": 12, "medio": 0.5}
_N = r"(\d{1,2}(?:[.,]5)?|" + "|".join(WORD_NUM) + r")"


@dataclass(frozen=True)
class DateInterval:
    """A possibly imprecise date: the true date lies in [earliest, latest]."""

    earliest: date
    latest: date
    granularity: str  # day | month | year | relative
    start: int  # offset of the expression inside the searched string
    end: int


def add_months(d: date, months: int) -> date:
    """Calendar month arithmetic with day clamping."""
    y, m = divmod(d.month - 1 + months, 12)
    year, month = d.year + y, m + 1
    return date(year, month, min(d.day, calendar.monthrange(year, month)[1]))


def _num(tok: str) -> float:
    return WORD_NUM[tok] if tok in WORD_NUM else float(tok.replace(",", "."))


def _relative(n: float, unit: str, anchor: date) -> tuple[date, date]:
    """'hace N <unit>' as interval [N+0.5, N-0.5] units before the anchor (assumption A3)."""
    if unit.startswith("ano"):
        lo, hi = n + 0.5, max(n - 0.5, 0)
        return add_months(anchor, -round(lo * 12)), add_months(anchor, -round(hi * 12))
    if unit.startswith("mes"):
        return anchor - timedelta(days=round((n + 0.5) * 30.44)), anchor - timedelta(days=round(max(n - 0.5, 0) * 30.44))
    days = 7 if unit.startswith("semana") else 1
    return anchor - timedelta(days=round((n + 0.5) * days)), anchor - timedelta(days=round(max(n - 0.5, 0) * days))


def find_dates(norm: str, anchor: date) -> list[DateInterval]:
    """All date expressions in a normalized string, as intervals, in order of appearance."""
    found: list[DateInterval] = []
    taken: list[tuple[int, int]] = []

    def add(m: re.Match[str], lo: date, hi: date, gran: str) -> None:
        if any(m.start() < e and s < m.end() for s, e in taken):
            return
        taken.append((m.start(), m.end()))
        found.append(DateInterval(lo, hi, gran, m.start(), m.end()))

    for m in re.finditer(rf"\b(\d{{1,2}}) de ({_M})(?: de(?:l)?)? (\d{{4}})\b", norm):
        d = date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))
        add(m, d, d, "day")
    for m in re.finditer(r"\b(\d{1,2})[/\-](\d{1,2})[/\-](\d{4})\b", norm):
        try:
            d = date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            continue
        add(m, d, d, "day")
    for m in re.finditer(rf"\b({_M})(?: de(?:l)?)? (\d{{4}})\b", norm):
        y, mo = int(m.group(2)), MONTHS[m.group(1)]
        add(m, date(y, mo, 1), date(y, mo, calendar.monthrange(y, mo)[1]), "month")
    for m in re.finditer(rf"\bhace {_N} (anos?|mes(?:es)?|semanas?|dias?)\b", norm):
        lo, hi = _relative(_num(m.group(1)), m.group(2), anchor)
        add(m, lo, hi, "relative")
    for m in re.finditer(rf"\b{_N} (anos?|mes(?:es)?) de evolucion\b", norm):
        lo, hi = _relative(_num(m.group(1)), m.group(2), anchor)
        add(m, lo, hi, "relative")
    for m in re.finditer(r"\b((?:19|20)\d{2})\b", norm):
        y = int(m.group(1))
        add(m, date(y, 1, 1), date(y, 12, 31), "year")
    return sorted(found, key=lambda x: x.start)


def note_date(norm_text: str) -> Optional[date]:
    """Date of the clinical encounter ('control ... del 2 de diciembre de 2026'), if stated."""
    m = re.search(rf"\b(?:control|consulta|atencion|evaluacion)[^.]{{0,40}}?\b(\d{{1,2}}) de ({_M}) de (\d{{4}})", norm_text)
    if not m:
        return None
    return date(int(m.group(3)), MONTHS[m.group(2)], int(m.group(1)))


def compare_to_threshold(iv: DateInterval, threshold: date) -> str:
    """'before' if the whole interval is ≤ threshold, 'after' if all > threshold, else 'crosses'."""
    if iv.latest <= threshold:
        return "before"
    if iv.earliest > threshold:
        return "after"
    return "crosses"
