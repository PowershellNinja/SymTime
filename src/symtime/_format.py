"""Human-readable formatting. Not lossless: use canonical text to store values."""

from __future__ import annotations

from dataclasses import dataclass
from typing import TYPE_CHECKING

from symtime._units import Unit

if TYPE_CHECKING:
    from symtime._duration import Decomposition


@dataclass(frozen=True, slots=True)
class Era:
    """Labels for the two sides of an epoch, such as ``Era(before="BQ", after="AQ")``.

    The epoch itself belongs to the ``after`` side.
    """

    before: str
    after: str


def render(decomposition: Decomposition, pattern: str, era: Era | None) -> str:
    d = decomposition
    fields = {
        "Y": str(d[Unit.YEAR]),
        "1Y": str(d[Unit.YEAR] + 1),
        "m": f"{d[Unit.MONTH]:02d}",
        "1m": f"{d[Unit.MONTH] + 1:02d}",
        "d": f"{d[Unit.DAY]:02d}",
        "1d": f"{d[Unit.DAY] + 1:02d}",
        "H": f"{d[Unit.HOUR]:02d}",
        "M": f"{d[Unit.MINUTE]:02d}",
        "S": f"{d[Unit.SECOND]:02d}",
        "f": f"{d[Unit.NANOSECOND]:09d}",
        "%": "%",
    }
    negative = d.sign < 0
    shows_sign = False
    out = []
    i = 0
    while i < len(pattern):
        if pattern[i] != "%":
            out.append(pattern[i])
            i += 1
            continue
        directive = pattern[i + 1 : i + 2]
        if directive == "1":
            directive = pattern[i + 1 : i + 3]
        if directive in fields:
            out.append(fields[directive])
        elif directive == "s":
            out.append("-" if negative else "")
            shows_sign = True
        elif directive == "E":
            if era is None:
                raise ValueError("%E needs an era")
            out.append(era.before if negative else era.after)
            shows_sign = True
        else:
            raise ValueError(f"unknown directive '%{directive}' in {pattern!r}")
        i += 1 + len(directive)
    if negative and not shows_sign:
        # Fields are magnitudes, so the output would read as a positive value.
        raise ValueError(f"{pattern!r} shows neither %s nor %E, and the value is negative")
    return "".join(out)
