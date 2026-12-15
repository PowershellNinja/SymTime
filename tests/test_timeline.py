import operator
import sys
from collections.abc import Callable

import pytest

from symtime import Duration, Epoch, Timestamp, UnrelatedEpochsError

Q_DAY = Epoch("Q-Day")
FOUNDING = Q_DAY.shifted("Founding", Duration(years=23))
OTHER = Epoch("Departure")


class TestEpoch:
    def test_root_epochs_are_identified_by_name(self) -> None:
        assert Epoch("Q-Day") == Q_DAY
        assert hash(Epoch("Q-Day")) == hash(Q_DAY)
        assert Epoch("Q-Day") != OTHER

    def test_root_properties(self) -> None:
        assert Q_DAY.name == "Q-Day"
        assert Q_DAY.parent is None
        assert Q_DAY.offset == Duration()
        assert Q_DAY.root is Q_DAY
        assert Q_DAY.offset_from_root == Duration()

    def test_derived_epoch_sits_on_its_parents_timeline(self) -> None:
        later = FOUNDING.shifted("Later", Duration(years=2))
        assert later.parent == FOUNDING
        assert later.offset == Duration(years=2)
        assert later.root == Q_DAY
        assert later.offset_from_root == Duration(years=25)

    def test_derived_identity_includes_root_and_offset(self) -> None:
        assert Q_DAY.shifted("Founding", Duration(years=23)) == FOUNDING
        assert Q_DAY.shifted("Founding", Duration(years=22)) != FOUNDING
        assert OTHER.shifted("Founding", Duration(years=23)) != FOUNDING
        assert Q_DAY.shifted("Other name", Duration(years=23)) != FOUNDING

    def test_related_means_same_root(self) -> None:
        assert FOUNDING.is_related(Q_DAY)
        assert FOUNDING.is_related(FOUNDING.shifted("Later", Duration(days=1)))
        assert not FOUNDING.is_related(OTHER)

    @pytest.mark.parametrize("name", ["", 5, None])
    def test_name_must_be_a_non_empty_string(self, name: object) -> None:
        with pytest.raises((TypeError, ValueError)):
            Epoch(name)  # type: ignore[arg-type]

    def test_shift_requires_a_duration(self) -> None:
        with pytest.raises(TypeError):
            Q_DAY.shifted("Founding", 5)  # type: ignore[arg-type]

    def test_repr_of_a_chain_deeper_than_the_recursion_limit(self) -> None:
        depth = sys.getrecursionlimit() + 100
        epoch = Q_DAY
        for i in range(depth):
            epoch = epoch.shifted(f"E{i}", Duration(days=1))
        text = repr(epoch)
        assert text.startswith("Epoch('Q-Day').shifted('E0', Duration(days=1))")
        assert text.count(".shifted(") == depth

    def test_repr(self) -> None:
        assert repr(Q_DAY) == "Epoch('Q-Day')"
        assert repr(FOUNDING) == "Epoch('Q-Day').shifted('Founding', Duration(years=23))"


class TestTimestamp:
    def test_at_builds_a_timestamp_from_units(self) -> None:
        t = Q_DAY.at(years=25, months=3, days=12)
        assert t.epoch == Q_DAY
        assert t.offset == Duration(years=25, months=3, days=12)
        assert t == Timestamp(Q_DAY, Duration(years=25, months=3, days=12))

    def test_constructor_checks_types(self) -> None:
        with pytest.raises(TypeError):
            Timestamp("Q-Day", Duration())  # type: ignore[arg-type]
        with pytest.raises(TypeError):
            Timestamp(Q_DAY, 5)  # type: ignore[arg-type]

    def test_add_and_subtract_durations(self) -> None:
        t = Q_DAY.at(days=10)
        assert t + Duration(days=1) == Q_DAY.at(days=11)
        assert Duration(days=1) + t == Q_DAY.at(days=11)
        assert t - Duration(days=11) == Q_DAY.at(days=-1)
        assert (t + Duration(days=1)).epoch == Q_DAY

    def test_difference_of_related_timestamps(self) -> None:
        assert FOUNDING.at(years=2) - Q_DAY.at(years=20) == Duration(years=5)

    def test_difference_of_unrelated_timestamps_raises(self) -> None:
        with pytest.raises(UnrelatedEpochsError):
            _ = Q_DAY.at() - OTHER.at()

    def test_unrelated_epochs_error_is_a_type_error(self) -> None:
        with pytest.raises(TypeError):
            _ = Q_DAY.at() - OTHER.at()

    def test_same_point_on_related_epochs_is_equal_and_hashes_equal(self) -> None:
        a = Q_DAY.at(years=25)
        b = FOUNDING.at(years=2)
        assert a == b
        assert hash(a) == hash(b)
        assert len({a, b}) == 1

    def test_different_points_are_not_equal(self) -> None:
        assert Q_DAY.at(years=25) != FOUNDING.at(years=25)

    def test_unrelated_timestamps_are_never_equal_and_do_not_raise(self) -> None:
        assert Q_DAY.at() != OTHER.at()
        assert len({Q_DAY.at(), OTHER.at()}) == 2

    def test_ordering_of_related_timestamps(self) -> None:
        assert Q_DAY.at(years=22) < FOUNDING.at() <= Q_DAY.at(years=23)
        assert FOUNDING.at(days=1) > Q_DAY.at(years=23) >= FOUNDING.at()

    @pytest.mark.parametrize("op", [operator.lt, operator.le, operator.gt, operator.ge])
    def test_ordering_of_unrelated_timestamps_raises(
        self, op: Callable[[Timestamp, Timestamp], bool]
    ) -> None:
        with pytest.raises(UnrelatedEpochsError):
            op(Q_DAY.at(), OTHER.at())

    def test_rebase_keeps_the_point_and_changes_the_coordinates(self) -> None:
        event = Q_DAY.at(years=25, months=3, days=12)
        rebased = event.rebase(FOUNDING)
        assert rebased.epoch == FOUNDING
        assert rebased.offset == Duration(years=2, months=3, days=12)
        assert rebased == event
        assert rebased.rebase(Q_DAY).offset == event.offset

    def test_rebase_to_an_epoch_after_the_point_gives_a_negative_offset(self) -> None:
        assert Q_DAY.at(years=1).rebase(FOUNDING).offset == Duration(years=-22)

    def test_rebase_to_an_unrelated_epoch_raises(self) -> None:
        with pytest.raises(UnrelatedEpochsError):
            Q_DAY.at().rebase(OTHER)

    def test_repr(self) -> None:
        assert repr(Q_DAY.at(days=2)) == "Timestamp(Epoch('Q-Day'), Duration(days=2))"


class TestTimestampText:
    def test_str_is_canonical(self) -> None:
        assert str(Q_DAY.at(years=25, days=1)) == "+25:00:01:00:00:00.000000000@Q-Day"

    def test_parse_finds_the_epoch_by_name(self) -> None:
        t = Timestamp.parse("+2:00:00:00:00:00.000000000@Founding", [Q_DAY, FOUNDING])
        assert t.epoch == FOUNDING
        assert t == Q_DAY.at(years=25)

    def test_epoch_names_may_contain_at_signs(self) -> None:
        odd = Epoch("a@b")
        t = odd.at(days=1)
        assert Timestamp.parse(str(t), [odd]) == t

    def test_parse_rejects_unknown_epoch(self) -> None:
        with pytest.raises(ValueError):
            Timestamp.parse("+0:00:00:00:00:00.000000000@Nowhere", [Q_DAY])

    def test_parse_rejects_ambiguous_epoch_names(self) -> None:
        twin = OTHER.shifted("Q-Day", Duration(days=1))
        with pytest.raises(ValueError):
            Timestamp.parse("+0:00:00:00:00:00.000000000@Q-Day", [Q_DAY, twin])

    @pytest.mark.parametrize(
        "text",
        ["+0:00:00:00:00:00.000000000", "+0:00:00:00:00:00.000000000@", "nonsense@Q-Day"],
    )
    def test_parse_rejects_malformed_text(self, text: str) -> None:
        with pytest.raises(ValueError):
            Timestamp.parse(text, [Q_DAY])
