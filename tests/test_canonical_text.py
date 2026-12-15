import pytest

from symtime import Duration

EXAMPLES = [
    (Duration(), "+0:00:00:00:00:00.000000000"),
    (Duration(nanoseconds=-1), "-0:00:00:00:00:00.000000001"),
    (
        Duration(years=25, months=3, days=12, hours=4, minutes=5, seconds=6, nanoseconds=7),
        "+25:03:12:04:05:06.000000007",
    ),
    (Duration(years=-1, days=-2), "-1:00:02:00:00:00.000000000"),
    (Duration(years=10**30), "+" + str(10**30) + ":00:00:00:00:00.000000000"),
    (
        Duration(years=1) - Duration(nanoseconds=1),
        "+0:11:29:23:59:59.999999999",
    ),
]


@pytest.mark.parametrize(("duration", "text"), EXAMPLES)
def test_str_is_canonical_text(duration: Duration, text: str) -> None:
    assert str(duration) == text


@pytest.mark.parametrize(("duration", "text"), EXAMPLES)
def test_parse_reads_canonical_text(duration: Duration, text: str) -> None:
    assert Duration.parse(text) == duration


@pytest.mark.parametrize(
    "text",
    [
        "0:00:00:00:00:00.000000000",  # sign missing
        "-0:00:00:00:00:00.000000000",  # zero is always +
        "+00:00:00:00:00:00.000000000",  # padded years
        "+01:00:00:00:00:00.000000000",  # padded years
        "+0:12:00:00:00:00.000000000",  # month out of range
        "+0:00:30:00:00:00.000000000",  # day out of range
        "+0:00:00:24:00:00.000000000",  # hour out of range
        "+0:00:00:00:60:00.000000000",  # minute out of range
        "+0:00:00:00:00:60.000000000",  # second out of range
        "+0:0:00:00:00:00.000000000",  # field not two digits
        "+0:00:00:00:00:00.00000000",  # fraction not nine digits
        "+0:00:00:00:00:00",  # fraction missing
        "+0:00:00:00:00:00.000000000\n",  # trailing newline
        " +0:00:00:00:00:00.000000000",  # leading space
        "+\u0663:00:00:00:00:00.000000000",  # non-ASCII digit
        "+0025-03-12T04:05:06",  # ISO 8601 shape
        "",
    ],
)
def test_parse_rejects_anything_not_canonical(text: str) -> None:
    with pytest.raises(ValueError):
        Duration.parse(text)


def test_parse_rejects_non_strings() -> None:
    with pytest.raises(TypeError):
        Duration.parse(b"+0:00:00:00:00:00.000000000")  # type: ignore[arg-type]
