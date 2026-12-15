from enum import Enum

_SECOND = 10**9
_DAY = 86_400 * _SECOND


class Unit(Enum):
    """A unit of fixed length. Its value is its length in nanoseconds."""

    NANOSECOND = 1
    MICROSECOND = 1_000
    MILLISECOND = 1_000_000
    SECOND = _SECOND
    MINUTE = 60 * _SECOND
    HOUR = 3_600 * _SECOND
    DAY = _DAY
    WEEK = 7 * _DAY
    MONTH = 30 * _DAY
    YEAR = 360 * _DAY

    @property
    def nanoseconds(self) -> int:
        """Length of the unit in nanoseconds."""
        return self.value

    @property
    def keyword(self) -> str:
        """The keyword argument name for this unit, such as ``"days"``."""
        return self.name.lower() + "s"


DEFAULT_UNITS: tuple[Unit, ...] = (
    Unit.YEAR,
    Unit.MONTH,
    Unit.DAY,
    Unit.HOUR,
    Unit.MINUTE,
    Unit.SECOND,
)
