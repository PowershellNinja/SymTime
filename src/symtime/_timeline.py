from __future__ import annotations

from collections.abc import Iterable
from typing import final, overload

from symtime._duration import Duration, Number
from symtime._errors import UnrelatedEpochsError
from symtime._format import Era


@final
class Epoch:
    """A named reference point.

    A root epoch, ``Epoch(name)``, starts its own timeline and is identified by
    its name. A derived epoch, ``epoch.shifted(name, offset)``, lies on its
    parent's timeline. Two epochs are related if they share a root.
    """

    __slots__ = ("_name", "_offset", "_offset_from_root", "_parent", "_root")
    _name: str
    _parent: Epoch | None
    _offset: Duration
    _root: Epoch
    _offset_from_root: Duration

    def __init__(self, name: str) -> None:
        _check_name(name)
        self._name = name
        self._parent = None
        self._offset = Duration()
        self._root = self
        self._offset_from_root = Duration()

    def shifted(self, name: str, offset: Duration) -> Epoch:
        """A new epoch at ``offset`` from this one, on the same timeline."""
        _check_name(name)
        if not isinstance(offset, Duration):
            raise TypeError(f"offset must be a Duration, not {type(offset).__name__}")
        epoch = object.__new__(Epoch)
        epoch._name = name
        epoch._parent = self
        epoch._offset = offset
        epoch._root = self._root
        epoch._offset_from_root = self._offset_from_root + offset
        return epoch

    @property
    def name(self) -> str:
        return self._name

    @property
    def parent(self) -> Epoch | None:
        """The epoch this one was derived from, or None for a root."""
        return self._parent

    @property
    def offset(self) -> Duration:
        """Offset from the parent (zero for a root)."""
        return self._offset

    @property
    def root(self) -> Epoch:
        """The root epoch of this timeline."""
        return self._root

    @property
    def offset_from_root(self) -> Duration:
        return self._offset_from_root

    def is_related(self, other: Epoch) -> bool:
        """True if both epochs lie on the same timeline (share a root)."""
        return self._root == other._root

    def at(self, **units: Number) -> Timestamp:
        """The timestamp at the given offset from this epoch, e.g. ``at(years=25)``."""
        return Timestamp(self, Duration(**units))

    def _key(self) -> tuple[str, str, Duration]:
        return (self._name, self._root._name, self._offset_from_root)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Epoch):
            return self._key() == other._key()
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._key())

    def __repr__(self) -> str:
        # A loop, not recursion: chains may be deeper than the recursion limit.
        shifts = []
        epoch = self
        while epoch._parent is not None:
            shifts.append(f".shifted({epoch._name!r}, {epoch._offset!r})")
            epoch = epoch._parent
        return f"Epoch({epoch._name!r})" + "".join(reversed(shifts))


@final
class Timestamp:
    """A point in time, given as an offset from an epoch.

    Timestamps on related epochs compare by the point they denote. Unrelated
    timestamps are never equal, and ordering or subtracting them raises
    UnrelatedEpochsError.
    """

    __slots__ = ("_epoch", "_offset")
    _epoch: Epoch
    _offset: Duration

    def __init__(self, epoch: Epoch, offset: Duration) -> None:
        if not isinstance(epoch, Epoch):
            raise TypeError(f"epoch must be an Epoch, not {type(epoch).__name__}")
        if not isinstance(offset, Duration):
            raise TypeError(f"offset must be a Duration, not {type(offset).__name__}")
        self._epoch = epoch
        self._offset = offset

    @property
    def epoch(self) -> Epoch:
        return self._epoch

    @property
    def offset(self) -> Duration:
        """Offset from the epoch."""
        return self._offset

    @property
    def offset_from_root(self) -> Duration:
        """Offset from the root of the epoch's timeline."""
        return self._epoch.offset_from_root + self._offset

    def rebase(self, epoch: Epoch) -> Timestamp:
        """The same point, expressed against another epoch on the same timeline."""
        self._require_related(epoch)
        return Timestamp(epoch, self.offset_from_root - epoch.offset_from_root)

    def _require_related(self, epoch: Epoch) -> None:
        if not self._epoch.is_related(epoch):
            raise UnrelatedEpochsError(
                f"{self._epoch.name!r} and {epoch.name!r} lie on unrelated timelines"
            )

    # Text

    @classmethod
    def parse(cls, text: str, epochs: Iterable[Epoch]) -> Timestamp:
        """Read ``<canonical duration>@<epoch name>``, finding the epoch by name in ``epochs``."""
        if not isinstance(text, str):
            raise TypeError(f"expected str, not {type(text).__name__}")
        offset_text, separator, name = text.partition("@")
        if not separator:
            raise ValueError(f"timestamp text has no '@<epoch>': {text!r}")
        matches = {epoch for epoch in epochs if epoch.name == name}
        if not matches:
            raise ValueError(f"no epoch named {name!r}")
        if len(matches) > 1:
            raise ValueError(f"more than one epoch named {name!r}")
        return cls(matches.pop(), Duration.parse(offset_text))

    def __str__(self) -> str:
        return f"{self._offset}@{self._epoch.name}"

    def format(self, pattern: str, era: Era | None = None) -> str:
        """Human-readable text of the offset from the epoch; see ``Duration.format``."""
        return self._offset.format(pattern, era)

    def __repr__(self) -> str:
        return f"Timestamp({self._epoch!r}, {self._offset!r})"

    # Arithmetic

    def __add__(self, other: Duration) -> Timestamp:
        if isinstance(other, Duration):
            return Timestamp(self._epoch, self._offset + other)
        return NotImplemented

    __radd__ = __add__

    @overload
    def __sub__(self, other: Duration) -> Timestamp: ...
    @overload
    def __sub__(self, other: Timestamp) -> Duration: ...
    def __sub__(self, other: Duration | Timestamp) -> Timestamp | Duration:
        if isinstance(other, Duration):
            return Timestamp(self._epoch, self._offset - other)
        if isinstance(other, Timestamp):
            return self._position_against(other)
        return NotImplemented

    # Comparison

    def _key(self) -> tuple[str, Duration]:
        return (self._epoch.root.name, self.offset_from_root)

    def __eq__(self, other: object) -> bool:
        if isinstance(other, Timestamp):
            return self._key() == other._key()
        return NotImplemented

    def __hash__(self) -> int:
        return hash(self._key())

    def _position_against(self, other: Timestamp) -> Duration:
        self._require_related(other._epoch)
        return self.offset_from_root - other.offset_from_root

    def __lt__(self, other: Timestamp) -> bool:
        if isinstance(other, Timestamp):
            return self._position_against(other) < Duration()
        return NotImplemented

    def __le__(self, other: Timestamp) -> bool:
        if isinstance(other, Timestamp):
            return self._position_against(other) <= Duration()
        return NotImplemented

    def __gt__(self, other: Timestamp) -> bool:
        if isinstance(other, Timestamp):
            return self._position_against(other) > Duration()
        return NotImplemented

    def __ge__(self, other: Timestamp) -> bool:
        if isinstance(other, Timestamp):
            return self._position_against(other) >= Duration()
        return NotImplemented


def _check_name(name: object) -> None:
    if not isinstance(name, str):
        raise TypeError(f"epoch name must be str, not {type(name).__name__}")
    if not name:
        raise ValueError("epoch name must not be empty")
