"""Exact, epoch-independent time arithmetic with fixed-length units."""

from symtime._duration import Decomposition, Duration
from symtime._errors import InconsistentLinkError, InexactError, UnrelatedEpochsError
from symtime._format import Era
from symtime._graph import EpochGraph
from symtime._json import dump_epochs, load_epochs
from symtime._timeline import Epoch, Timestamp
from symtime._units import DEFAULT_UNITS, Unit

__version__ = "0.1.0"

__all__ = [
    "DEFAULT_UNITS",
    "Decomposition",
    "Duration",
    "Epoch",
    "EpochGraph",
    "Era",
    "InconsistentLinkError",
    "InexactError",
    "Timestamp",
    "Unit",
    "UnrelatedEpochsError",
    "dump_epochs",
    "load_epochs",
]
