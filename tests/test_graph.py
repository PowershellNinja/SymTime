import pytest

from symtime import (
    Duration,
    Epoch,
    EpochGraph,
    InconsistentLinkError,
    UnrelatedEpochsError,
)

Q_DAY = Epoch("Q-Day")
FOUNDING = Q_DAY.shifted("Founding", Duration(years=23))
DEPARTURE = Epoch("Departure")
LANDING = DEPARTURE.shifted("Landing", Duration(years=40))
THIRD = Epoch("Third")

# Departure happened 5 years before Q-Day.
GRAPH = EpochGraph().link(Q_DAY, DEPARTURE, Duration(years=-5))


class TestLink:
    def test_link_direction_is_b_equals_a_plus_offset(self) -> None:
        assert GRAPH.rebase(DEPARTURE.at(), Q_DAY) == Q_DAY.at(years=-5)
        assert GRAPH.rebase(Q_DAY.at(), DEPARTURE) == DEPARTURE.at(years=5)

    def test_links_are_recorded_as_given(self) -> None:
        assert GRAPH.links == ((Q_DAY, DEPARTURE, Duration(years=-5)),)

    def test_derived_epochs_take_their_offsets_into_account(self) -> None:
        # Landing = Departure + 40y = Q-Day + 35y; Founding = Q-Day + 23y.
        assert GRAPH.between(FOUNDING.at(), LANDING.at()) == Duration(years=12)
        graph = EpochGraph().link(FOUNDING, LANDING, Duration(years=12))
        assert graph.rebase(DEPARTURE.at(), Q_DAY) == Q_DAY.at(years=-5)

    def test_links_are_transitive(self) -> None:
        graph = GRAPH.link(DEPARTURE, THIRD, Duration(days=1))
        assert graph.rebase(THIRD.at(), Q_DAY) == Q_DAY.at(years=-5, days=1)

    def test_joining_two_linked_groups(self) -> None:
        fourth = Epoch("Fourth")
        left = EpochGraph().link(Q_DAY, DEPARTURE, Duration(years=-5))
        both = left.link(THIRD, fourth, Duration(days=2)).link(DEPARTURE, fourth, Duration(days=7))
        # Third = Fourth - 2d = Departure + 5d = Q-Day - 5y + 5d.
        assert both.rebase(THIRD.at(), Q_DAY) == Q_DAY.at(years=-5, days=5)
        assert both.rebase(fourth.at(), Q_DAY) == Q_DAY.at(years=-5, days=7)

    def test_graph_is_immutable(self) -> None:
        empty = EpochGraph()
        empty.link(Q_DAY, DEPARTURE, Duration(years=-5))
        assert empty.links == ()
        with pytest.raises(UnrelatedEpochsError):
            empty.between(Q_DAY.at(), DEPARTURE.at())

    def test_link_requires_epochs_and_a_duration(self) -> None:
        with pytest.raises(TypeError):
            EpochGraph().link(Q_DAY, DEPARTURE, 5)  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            EpochGraph().link("Q-Day", DEPARTURE, Duration())  # type: ignore[arg-type]


class TestConsistency:
    def test_agreeing_link_is_accepted_without_effect(self) -> None:
        again = GRAPH.link(DEPARTURE, Q_DAY, Duration(years=5))
        assert again.links == GRAPH.links

    def test_contradicting_link_raises(self) -> None:
        with pytest.raises(InconsistentLinkError):
            GRAPH.link(Q_DAY, DEPARTURE, Duration(years=-4))

    def test_contradiction_along_a_path_raises(self) -> None:
        graph = GRAPH.link(DEPARTURE, THIRD, Duration(days=1))
        with pytest.raises(InconsistentLinkError):
            graph.link(Q_DAY, THIRD, Duration(years=-5, days=2))
        assert graph.link(Q_DAY, THIRD, Duration(years=-5, days=1)).links == graph.links

    def test_contradiction_with_a_derivation_raises(self) -> None:
        with pytest.raises(InconsistentLinkError):
            EpochGraph().link(Q_DAY, FOUNDING, Duration(years=22))
        assert EpochGraph().link(Q_DAY, FOUNDING, Duration(years=23)).links == ()

    def test_inconsistent_link_error_is_a_value_error(self) -> None:
        with pytest.raises(ValueError):
            GRAPH.link(Q_DAY, DEPARTURE, Duration())


class TestCrossTimelineOperations:
    def test_between_is_second_minus_first(self) -> None:
        assert GRAPH.between(Q_DAY.at(), DEPARTURE.at()) == Duration(years=-5)

    def test_compare(self) -> None:
        assert GRAPH.compare(DEPARTURE.at(), Q_DAY.at()) == -1
        assert GRAPH.compare(Q_DAY.at(), DEPARTURE.at()) == 1
        assert GRAPH.compare(DEPARTURE.at(years=5), Q_DAY.at()) == 0

    def test_works_on_related_timestamps_without_links(self) -> None:
        assert EpochGraph().rebase(Q_DAY.at(years=25), FOUNDING) == FOUNDING.at(years=2)

    def test_no_path_raises(self) -> None:
        with pytest.raises(UnrelatedEpochsError):
            GRAPH.rebase(THIRD.at(), Q_DAY)
        with pytest.raises(UnrelatedEpochsError):
            GRAPH.between(THIRD.at(), Q_DAY.at())
        with pytest.raises(UnrelatedEpochsError):
            GRAPH.compare(THIRD.at(), Q_DAY.at())

    def test_links_never_change_timestamp_equality_or_ordering(self) -> None:
        a, b = DEPARTURE.at(years=5), Q_DAY.at()
        assert GRAPH.compare(a, b) == 0
        assert a != b
        with pytest.raises(UnrelatedEpochsError):
            _ = a < b
