from __future__ import annotations

from typing import Literal, final

from symtime._duration import Duration
from symtime._errors import InconsistentLinkError, UnrelatedEpochsError
from symtime._timeline import Epoch, Timestamp

type Link = tuple[Epoch, Epoch, Duration]


@final
class EpochGraph:
    """Known offsets between epochs on independent timelines.

    The graph is immutable: ``link`` returns a new graph. Operations across
    timelines go through the graph explicitly; links never change how
    Timestamps compare on their own.
    """

    __slots__ = ("_links", "_placement")
    _links: tuple[Link, ...]
    # Root epoch -> (representative root of its linked group, root's offset from it).
    # Roots that were never linked are absent and represent themselves.
    _placement: dict[Epoch, tuple[Epoch, Duration]]

    def __init__(self) -> None:
        self._links = ()
        self._placement = {}

    @property
    def links(self) -> tuple[Link, ...]:
        """The recorded links ``(a, b, offset)``, each meaning ``b = a + offset``."""
        return self._links

    def link(self, a: Epoch, b: Epoch, offset: Duration) -> EpochGraph:
        """A new graph that also knows ``b = a + offset``.

        Raises InconsistentLinkError if the graph or the epochs' own
        derivation already imply a different offset. A link that agrees
        with what is already known is accepted and changes nothing.
        """
        if not (isinstance(a, Epoch) and isinstance(b, Epoch)):
            raise TypeError("a and b must be Epochs")
        if not isinstance(offset, Duration):
            raise TypeError(f"offset must be a Duration, not {type(offset).__name__}")
        group_a, position_a = self._locate(a)
        group_b, position_b = self._locate(b)
        if group_a == group_b:
            known = position_b - position_a
            if known != offset:
                raise InconsistentLinkError(
                    f"{b.name!r} is already known to be {known} from {a.name!r}, not {offset}"
                )
            return self
        # group_b + position_b = group_a + position_a + offset
        shift = position_a + offset - position_b
        placement = dict(self._placement)
        placement[group_b] = (group_a, shift)
        for root, (group, position) in self._placement.items():
            if group == group_b:
                placement[root] = (group_a, shift + position)
        graph = object.__new__(EpochGraph)
        graph._links = (*self._links, (a, b, offset))
        graph._placement = placement
        return graph

    def rebase(self, timestamp: Timestamp, epoch: Epoch) -> Timestamp:
        """The same point, expressed against ``epoch``, which may lie on a linked timeline."""
        group_t, position_t = self._locate_point(timestamp)
        group_e, position_e = self._locate(epoch)
        self._require_same_group(group_t, group_e)
        return Timestamp(epoch, position_t - position_e)

    def between(self, first: Timestamp, second: Timestamp) -> Duration:
        """``second - first``, across linked timelines."""
        group_1, position_1 = self._locate_point(first)
        group_2, position_2 = self._locate_point(second)
        self._require_same_group(group_1, group_2)
        return position_2 - position_1

    def compare(self, first: Timestamp, second: Timestamp) -> Literal[-1, 0, 1]:
        """-1, 0 or 1 as ``first`` is before, at or after ``second``."""
        difference = self.between(second, first)
        if difference < Duration():
            return -1
        return 1 if difference else 0

    def _locate(self, epoch: Epoch) -> tuple[Epoch, Duration]:
        root = epoch.root
        group, position = self._placement.get(root, (root, Duration()))
        return group, position + epoch.offset_from_root

    def _locate_point(self, timestamp: Timestamp) -> tuple[Epoch, Duration]:
        group, position = self._locate(timestamp.epoch)
        return group, position + timestamp.offset

    @staticmethod
    def _require_same_group(a: Epoch, b: Epoch) -> None:
        if a != b:
            raise UnrelatedEpochsError(
                f"no known offset between the timelines of {a.name!r} and {b.name!r}"
            )

    def __repr__(self) -> str:
        return f"<EpochGraph with {len(self._links)} links>"
