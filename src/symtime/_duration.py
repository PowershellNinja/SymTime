from __future__ import annotations

import re
from collections.abc import Iterable
from dataclasses import dataclass
from fractions import Fraction
from typing import Literal, TypeIs, final, overload

from symtime._errors import InexactError
from symtime._format import Era, render
from symtime._units import DEFAULT_UNITS, Unit

type Number = int | Fraction

# [0-9] rather than \d, which also matches non-ASCII digits.
_CANONICAL = re.compile(
    r"([+-])(0|[1-9][0-9]*):([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2}):([0-9]{2})\.([0-9]{9})"
)
# Each canonical field with the number of it that makes one of the next larger unit.
_CANONICAL_FIELDS = (
    (Unit.MONTH, 12),
    (Unit.DAY, 30),
    (Unit.HOUR, 24),
    (Unit.MINUTE, 60),
    (Unit.SECOND, 60),
)


def _is_int(value: object) -> TypeIs[int]:
    # bool is an int subclass, but Duration(seconds=True) is a bug, not a duration.
    return isinstance(value, int) and not isinstance(value, bool)


def _whole_nanoseconds(value: Number) -> int:
    if isinstance(value, int):
        return value
    if value.denominator != 1:
        raise InexactError(f"{value} is not a whole number of nanoseconds")
    return value.numerator


@dataclass(frozen=True, slots=True)
class Decomposition:
    """A duration split into whole units, largest first.

    ``sign`` is 1 or -1 (1 for zero), and every part is non-negative.
    Nanoseconds are always the last part, so the split is lossless.
    """

    sign: Literal[1, -1]
    parts: tuple[tuple[Unit, int], ...]

    def __getitem__(self, unit: Unit) -> int:
        for part, quantity in self.parts:
            if part is unit:
                return quantity
        raise KeyError(unit)


@final
class Duration:
    """A signed interval of time, stored as an exact integer number of nanoseconds.

    Units have fixed lengths: a month is 30 days and a year is 360 days.
    """

    __slots__ = ("_ns",)
    _ns: int

    def __init__(
        self,
        *,
        years: Number = 0,
        months: Number = 0,
        weeks: Number = 0,
        days: Number = 0,
        hours: Number = 0,
        minutes: Number = 0,
        seconds: Number = 0,
        milliseconds: Number = 0,
        microseconds: Number = 0,
        nanoseconds: Number = 0,
    ) -> None:
        total: Number = 0
        for unit, value in (
            (Unit.YEAR, years),
            (Unit.MONTH, months),
            (Unit.WEEK, weeks),
            (Unit.DAY, days),
            (Unit.HOUR, hours),
            (Unit.MINUTE, minutes),
            (Unit.SECOND, seconds),
            (Unit.MILLISECOND, milliseconds),
            (Unit.MICROSECOND, microseconds),
            (Unit.NANOSECOND, nanoseconds),
        ):
            if not (_is_int(value) or isinstance(value, Fraction)):
                raise TypeError(
                    f"{unit.keyword} must be int or Fraction, not {type(value).__name__}"
                )
            total += value * unit.nanoseconds
        self._ns = _whole_nanoseconds(total)

    @classmethod
    def _of(cls, nanoseconds: int) -> Duration:
        duration = object.__new__(cls)
        duration._ns = nanoseconds
        return duration

    @property
    def total_nanoseconds(self) -> int:
        """The exact length in nanoseconds."""
        return self._ns

    def total(self, unit: Unit) -> Fraction:
        """The exact length in ``unit``, for example 1.5 days as ``Fraction(3, 2)``."""
        return Fraction(self._ns, unit.nanoseconds)

    def decompose(self, units: Iterable[Unit] = DEFAULT_UNITS) -> Decomposition:
        """Split into whole ``units`` (sign-magnitude), with nanoseconds added last."""
        chosen = set(units)
        for unit in chosen:
            if not isinstance(unit, Unit):
                raise TypeError(f"expected Unit, not {type(unit).__name__}")
        chosen.add(Unit.NANOSECOND)
        rest = abs(self._ns)
        parts = []
        for unit in sorted(chosen, key=lambda u: u.nanoseconds, reverse=True):
            quantity, rest = divmod(rest, unit.nanoseconds)
            parts.append((unit, quantity))
        return Decomposition(-1 if self._ns < 0 else 1, tuple(parts))

    # Canonical text

    @classmethod
    def parse(cls, text: str) -> Duration:
        """Read canonical text, ``[+-]Y:MM:DD:hh:mm:ss.nnnnnnnnn``. Anything else is rejected."""
        if not isinstance(text, str):
            raise TypeError(f"expected str, not {type(text).__name__}")
        match = _CANONICAL.fullmatch(text)
        if match is None:
            raise ValueError(f"not canonical duration text: {text!r}")
        sign, years, *fields, fraction = match.groups()
        total = int(years) * Unit.YEAR.nanoseconds + int(fraction)
        for (unit, limit), field in zip(_CANONICAL_FIELDS, fields, strict=True):
            quantity = int(field)
            if quantity >= limit:
                raise ValueError(f"{unit.keyword} out of range in {text!r}")
            total += quantity * unit.nanoseconds
        if sign == "-":
            if total == 0:
                raise ValueError(f"zero is written with '+': {text!r}")
            total = -total
        return cls._of(total)

    def __str__(self) -> str:
        """Canonical text: ``[+-]Y:MM:DD:hh:mm:ss.nnnnnnnnn``, one string per value."""
        d = self.decompose()
        sign = "-" if d.sign < 0 else "+"
        return (
            f"{sign}{d[Unit.YEAR]}:{d[Unit.MONTH]:02d}:{d[Unit.DAY]:02d}:"
            f"{d[Unit.HOUR]:02d}:{d[Unit.MINUTE]:02d}:{d[Unit.SECOND]:02d}."
            f"{d[Unit.NANOSECOND]:09d}"
        )

    def format(self, pattern: str, era: Era | None = None) -> str:
        """Human-readable text. Not lossless; use ``str()`` to store a value.

        Directives: ``%Y %m %d`` years, months and days elapsed (from 0);
        ``%1Y %1m %1d`` the same counted from 1; ``%H %M %S`` hours, minutes,
        seconds; ``%f`` nanoseconds (9 digits); ``%s`` ``-`` when negative;
        ``%E`` the era label; ``%%`` a literal ``%``. A negative value needs
        ``%s`` or ``%E``.
        """
        return render(self.decompose(), pattern, era)

    # Arithmetic

    def __add__(self, other: Duration) -> Duration:
        if isinstance(other, Duration):
            return Duration._of(self._ns + other._ns)
        return NotImplemented

    def __sub__(self, other: Duration) -> Duration:
        if isinstance(other, Duration):
            return Duration._of(self._ns - other._ns)
        return NotImplemented

    def __neg__(self) -> Duration:
        return Duration._of(-self._ns)

    def __pos__(self) -> Duration:
        return self

    def __abs__(self) -> Duration:
        return Duration._of(abs(self._ns))

    def __mul__(self, factor: int | Fraction) -> Duration:
        if _is_int(factor):
            return Duration._of(self._ns * factor)
        if isinstance(factor, Fraction):
            return Duration._of(_whole_nanoseconds(self._ns * factor))
        return NotImplemented

    __rmul__ = __mul__

    @overload
    def __truediv__(self, divisor: Duration) -> Fraction: ...
    @overload
    def __truediv__(self, divisor: int) -> Duration: ...
    def __truediv__(self, divisor: int | Duration) -> Duration | Fraction:
        if isinstance(divisor, Duration):
            return Fraction(self._ns, divisor._ns)
        if _is_int(divisor):
            if divisor == 0:
                raise ZeroDivisionError("division of a Duration by zero")
            quotient, remainder = divmod(self._ns, divisor)
            if remainder:
                raise InexactError(f"{self!r} / {divisor} is not a whole number of nanoseconds")
            return Duration._of(quotient)
        return NotImplemented

    @overload
    def __floordiv__(self, divisor: Duration) -> int: ...
    @overload
    def __floordiv__(self, divisor: int) -> Duration: ...
    def __floordiv__(self, divisor: int | Duration) -> Duration | int:
        if isinstance(divisor, Duration):
            return self._ns // divisor._ns
        if _is_int(divisor):
            return Duration._of(self._ns // divisor)
        return NotImplemented

    def __mod__(self, divisor: Duration) -> Duration:
        if isinstance(divisor, Duration):
            return Duration._of(self._ns % divisor._ns)
        return NotImplemented

    def __divmod__(self, divisor: Duration) -> tuple[int, Duration]:
        if isinstance(divisor, Duration):
            quotient, remainder = divmod(self._ns, divisor._ns)
            return quotient, Duration._of(remainder)
        return NotImplemented

    # Comparison

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Duration):
            return self._ns == other._ns
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._ns)

    def __lt__(self, other: Duration) -> bool:
        if isinstance(other, Duration):
            return self._ns < other._ns
        return NotImplemented

    def __le__(self, other: Duration) -> bool:
        if isinstance(other, Duration):
            return self._ns <= other._ns
        return NotImplemented

    def __gt__(self, other: Duration) -> bool:
        if isinstance(other, Duration):
            return self._ns > other._ns
        return NotImplemented

    def __ge__(self, other: Duration) -> bool:
        if isinstance(other, Duration):
            return self._ns >= other._ns
        return NotImplemented

    def __bool__(self) -> bool:
        return self._ns != 0

    def __repr__(self) -> str:
        decomposition = self.decompose()
        fields = [
            f"{unit.keyword}={decomposition.sign * quantity}"
            for unit, quantity in decomposition.parts
            if quantity
        ]
        return f"Duration({', '.join(fields)})"

