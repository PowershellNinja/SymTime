class InexactError(ValueError):
    """The result is not a whole number of nanoseconds."""


class UnrelatedEpochsError(TypeError):
    """The operation needs a known relation between epochs, and there is none."""


class InconsistentLinkError(ValueError):
    """A link contradicts the offsets already known between two epochs."""
