import pytest

from symtime import Duration, Epoch, Era

SAMPLE = Duration(years=25, months=3, days=12, hours=4, minutes=5, seconds=6, nanoseconds=7)
BQ_AQ = Era(before="BQ", after="AQ")


@pytest.mark.parametrize(
    ("pattern", "expected"),
    [
        ("%Y", "25"),
        ("%m", "03"),
        ("%d", "12"),
        ("%H:%M:%S", "04:05:06"),
        ("%f", "000000007"),
        ("%1Y-%1m-%1d", "26-04-13"),
        ("100%%", "100%"),
        ("year %Y, day %d", "year 25, day 12"),
    ],
)
def test_directives(pattern: str, expected: str) -> None:
    assert SAMPLE.format(pattern) == expected


def test_elapsed_fields_start_at_zero_and_ordinal_at_one() -> None:
    assert Duration().format("%Y %m %d") == "0 00 00"
    assert Duration().format("%1Y %1m %1d") == "1 01 01"


def test_sign_directive() -> None:
    assert Duration(days=-2).format("%s%d") == "-02"
    assert Duration(days=2).format("%s%d") == "02"


def test_era_labels_each_side_of_the_epoch() -> None:
    assert Duration(years=25).format("%1Y %E", BQ_AQ) == "26 AQ"
    assert Duration().format("%1Y %E", BQ_AQ) == "1 AQ"
    assert Duration(years=-3).format("%1Y %E", BQ_AQ) == "4 BQ"


def test_the_moment_before_the_epoch_is_year_one_before() -> None:
    assert Duration(nanoseconds=-1).format("%1Y %E", BQ_AQ) == "1 BQ"


def test_negative_value_without_sign_or_era_is_refused() -> None:
    with pytest.raises(ValueError):
        Duration(days=-2).format("%d")


def test_era_directive_needs_an_era() -> None:
    with pytest.raises(ValueError):
        Duration().format("%E")


@pytest.mark.parametrize("pattern", ["%q", "%", "abc%", "%1", "%1H"])
def test_unknown_or_incomplete_directives_are_refused(pattern: str) -> None:
    with pytest.raises(ValueError):
        Duration().format(pattern)


def test_timestamp_formats_its_offset_from_its_own_epoch() -> None:
    q_day = Epoch("Q-Day")
    founding = q_day.shifted("Founding", Duration(years=23))
    event = q_day.at(years=25, months=3, days=12)
    assert event.format("%1Y-%1m-%1d %E", BQ_AQ) == "26-04-13 AQ"
    assert event.rebase(founding).format("year %Y") == "year 2"
