from decimal import Decimal
from fractions import Fraction

import pytest

from symtime import Duration, InexactError, Unit

DAY_NS = 86_400 * 10**9


class TestUnits:
    @pytest.mark.parametrize(
        ("unit", "nanoseconds"),
        [
            (Unit.NANOSECOND, 1),
            (Unit.MICROSECOND, 1_000),
            (Unit.MILLISECOND, 1_000_000),
            (Unit.SECOND, 10**9),
            (Unit.MINUTE, 60 * 10**9),
            (Unit.HOUR, 3_600 * 10**9),
            (Unit.DAY, DAY_NS),
            (Unit.WEEK, 7 * DAY_NS),
            (Unit.MONTH, 30 * DAY_NS),
            (Unit.YEAR, 360 * DAY_NS),
        ],
    )
    def test_each_unit_has_its_fixed_length(self, unit: Unit, nanoseconds: int) -> None:
        assert Duration(**{unit.keyword: 1}).total_nanoseconds == nanoseconds

    def test_year_is_twelve_months_of_thirty_days(self) -> None:
        assert Duration(years=1) == Duration(days=360) == Duration(months=12)

    def test_a_week_is_seven_days_and_not_part_of_a_month(self) -> None:
        assert Duration(weeks=1) == Duration(days=7)
        assert Duration(months=1) % Duration(weeks=1) == Duration(days=2)


class TestConstruction:
    def test_units_combine(self) -> None:
        d = Duration(years=1, months=2, days=3, hours=4, minutes=5, seconds=6, nanoseconds=7)
        expected = (
            360 * DAY_NS + 60 * DAY_NS + 3 * DAY_NS + 4 * 3_600 * 10**9 + 306 * 10**9 + 7
        )
        assert d.total_nanoseconds == expected

    def test_default_is_zero(self) -> None:
        assert Duration().total_nanoseconds == 0

    def test_negative_and_mixed_signs(self) -> None:
        assert Duration(days=1, hours=-24) == Duration()
        assert Duration(days=-2).total_nanoseconds == -2 * DAY_NS

    def test_exact_fraction_is_accepted(self) -> None:
        assert Duration(seconds=Fraction(1, 2)) == Duration(milliseconds=500)
        assert Duration(years=Fraction(1, 360)) == Duration(days=1)

    def test_fraction_below_a_nanosecond_is_rejected(self) -> None:
        with pytest.raises(InexactError):
            Duration(nanoseconds=Fraction(1, 2))

    def test_inexact_error_is_a_value_error(self) -> None:
        with pytest.raises(ValueError):
            Duration(seconds=Fraction(1, 3))

    @pytest.mark.parametrize("value", [0.5, 1.0, Decimal("1"), True, "1", None])
    def test_non_exact_types_are_rejected(self, value: object) -> None:
        with pytest.raises(TypeError):
            Duration(seconds=value)  # type: ignore[arg-type]

    def test_huge_values_are_exact(self) -> None:
        d = Duration(years=10**100) + Duration(nanoseconds=1)
        assert d.total_nanoseconds == 10**100 * 360 * DAY_NS + 1


class TestArithmetic:
    def test_add_and_subtract(self) -> None:
        assert Duration(days=1) + Duration(hours=1) == Duration(hours=25)
        assert Duration(days=1) - Duration(days=3) == Duration(days=-2)

    def test_negation_and_abs(self) -> None:
        assert -Duration(days=1) == Duration(days=-1)
        assert +Duration(days=1) == Duration(days=1)
        assert abs(Duration(days=-1)) == Duration(days=1)

    def test_multiply_by_int(self) -> None:
        assert Duration(days=1) * 3 == Duration(days=3)
        assert 3 * Duration(days=1) == Duration(days=3)
        assert Duration(days=1) * -2 == Duration(days=-2)

    def test_multiply_by_exact_fraction(self) -> None:
        assert Duration(days=1) * Fraction(1, 2) == Duration(hours=12)
        assert Fraction(1, 2) * Duration(days=1) == Duration(hours=12)

    def test_multiply_by_inexact_fraction_raises(self) -> None:
        with pytest.raises(InexactError):
            Duration(nanoseconds=1) * Fraction(1, 2)

    def test_divide_by_int_when_exact(self) -> None:
        assert Duration(days=1) / 2 == Duration(hours=12)
        assert Duration(nanoseconds=-6) / 3 == Duration(nanoseconds=-2)

    def test_divide_by_int_when_inexact_raises(self) -> None:
        with pytest.raises(InexactError):
            Duration(nanoseconds=7) / 2

    def test_divide_by_zero_raises(self) -> None:
        with pytest.raises(ZeroDivisionError):
            Duration(days=1) / 0
        with pytest.raises(ZeroDivisionError):
            Duration(days=1) / Duration()

    def test_floor_divide_by_int_floors(self) -> None:
        assert Duration(nanoseconds=7) // 2 == Duration(nanoseconds=3)
        assert Duration(nanoseconds=-7) // 2 == Duration(nanoseconds=-4)

    def test_duration_ratio_is_an_exact_fraction(self) -> None:
        ratio = Duration(days=1) / Duration(hours=16)
        assert ratio == Fraction(3, 2)
        assert isinstance(ratio, Fraction)

    def test_floor_divide_modulo_and_divmod_of_durations(self) -> None:
        assert Duration(days=10) // Duration(days=3) == 3
        assert Duration(days=10) % Duration(days=3) == Duration(days=1)
        assert divmod(Duration(days=10), Duration(days=3)) == (3, Duration(days=1))

    def test_modulo_follows_floor_semantics_for_negatives(self) -> None:
        assert divmod(Duration(days=-10), Duration(days=3)) == (-4, Duration(days=2))

    @pytest.mark.parametrize("operand", [0.5, 2.0, Decimal("2"), True])
    def test_float_and_other_operands_are_rejected(self, operand: object) -> None:
        d = Duration(days=1)
        with pytest.raises(TypeError):
            d * operand  # type: ignore[operator]
        with pytest.raises(TypeError):
            d / operand  # type: ignore[operator]
        with pytest.raises(TypeError):
            d // operand  # type: ignore[operator]

    def test_dividing_by_a_fraction_is_rejected(self) -> None:
        with pytest.raises(TypeError):
            Duration(days=1) / Fraction(1, 2)  # type: ignore[operator]

    def test_durations_do_not_add_to_numbers(self) -> None:
        with pytest.raises(TypeError):
            Duration(days=1) + 1  # type: ignore[operator]


class TestComparison:
    def test_ordering(self) -> None:
        assert Duration(days=-1) < Duration() < Duration(nanoseconds=1)
        assert Duration(days=1) <= Duration(hours=24) >= Duration(hours=24)
        assert Duration(days=2) > Duration(days=1)

    def test_equal_durations_hash_equal(self) -> None:
        assert hash(Duration(years=1)) == hash(Duration(days=360))
        assert len({Duration(years=1), Duration(days=360), Duration(days=1)}) == 2

    def test_not_equal_to_numbers(self) -> None:
        assert Duration() != 0
        with pytest.raises(TypeError):
            _ = Duration() < 0  # type: ignore[operator]

    def test_truthiness(self) -> None:
        assert not Duration()
        assert Duration(nanoseconds=-1)


class TestConversion:
    def test_total_is_exact(self) -> None:
        assert Duration(hours=36).total(Unit.DAY) == Fraction(3, 2)
        assert Duration(days=1).total(Unit.YEAR) == Fraction(1, 360)
        assert isinstance(Duration(days=2).total(Unit.DAY), Fraction)

    def test_whole_units_with_remainder(self) -> None:
        whole, rest = divmod(Duration(hours=50), Duration(days=1))
        assert (whole, rest) == (2, Duration(hours=2))


class TestDecompose:
    def test_default_units(self) -> None:
        d = Duration(years=25, months=3, days=12, hours=4, minutes=5, seconds=6, nanoseconds=7)
        parts = d.decompose()
        assert parts.sign == 1
        assert [(u, q) for u, q in parts.parts] == [
            (Unit.YEAR, 25),
            (Unit.MONTH, 3),
            (Unit.DAY, 12),
            (Unit.HOUR, 4),
            (Unit.MINUTE, 5),
            (Unit.SECOND, 6),
            (Unit.NANOSECOND, 7),
        ]

    def test_negative_is_sign_magnitude_not_floored(self) -> None:
        parts = Duration(years=-1, days=-2).decompose()
        assert parts.sign == -1
        assert parts[Unit.YEAR] == 1
        assert parts[Unit.MONTH] == 0
        assert parts[Unit.DAY] == 2

    def test_zero_has_positive_sign(self) -> None:
        assert Duration().decompose().sign == 1

    def test_custom_units_in_any_order_and_nanoseconds_always_last(self) -> None:
        parts = Duration(days=10, seconds=1, nanoseconds=5).decompose([Unit.DAY, Unit.WEEK])
        assert parts.parts == (
            (Unit.WEEK, 1),
            (Unit.DAY, 3),
            (Unit.NANOSECOND, 1_000_000_005),
        )

    def test_unknown_part_lookup_raises(self) -> None:
        with pytest.raises(KeyError):
            _ = Duration().decompose([Unit.DAY])[Unit.YEAR]

    def test_non_unit_is_rejected(self) -> None:
        with pytest.raises(TypeError):
            Duration().decompose(["days"])  # type: ignore[list-item]


class TestRepr:
    @pytest.mark.parametrize(
        "d",
        [
            Duration(),
            Duration(years=1, days=2, nanoseconds=3),
            Duration(years=-1, hours=-5),
        ],
    )
    def test_repr_evaluates_to_an_equal_duration(self, d: Duration) -> None:
        assert eval(repr(d), {"Duration": Duration}) == d

    def test_repr_is_readable(self) -> None:
        assert repr(Duration(years=-1, days=-2)) == "Duration(years=-1, days=-2)"
