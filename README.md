# SymTime

Exact, epoch-independent time arithmetic for Python.

> Time is a measurement. A calendar is a convention.

SymTime measures time in units of fixed length and keeps the choice of a
reference point (an *epoch*) separate from how distances are measured. It does
two things that plain integers or `datetime.timedelta` do not:

- **Exact arithmetic without limits.** Every value is a whole number of
  nanoseconds, stored as a Python `int`. No floats, no minimum or maximum date.
- **Timelines that refuse to guess.** Points measured from unrelated epochs are
  never silently compared. Offsets between independent timelines are recorded
  explicitly and checked for contradictions.

The library is inspired by the temporal standard Sym introduces in the novel
series *Echoes of the Last Light*, but nothing in it is specific to that story.

```
pip install symtime
```

Requires Python 3.13 or later. No runtime dependencies.

## Units

| Unit | Length |
|---|---|
| nanosecond | base unit |
| microsecond, millisecond, second | 1,000 of the unit before |
| minute, hour | 60 of the unit before |
| day | 24 hours |
| week | 7 days |
| month | 30 days |
| year | 12 months = 360 days |

**A SymTime year is 360 days, not a solar year, and a month is always 30
days.** There are no leap days, leap seconds, time zones or daylight saving
time. Weeks are a unit of length of their own; they do not divide months or
years.

## Durations

```python
from fractions import Fraction
from symtime import Duration, InexactError, Unit

assert Duration(years=1) == Duration(months=12) == Duration(days=360)
assert Duration(days=1) - Duration(days=3) == Duration(days=-2)

# Inputs are int or Fraction. float is refused, because it is not exact.
assert Duration(seconds=Fraction(1, 2)) == Duration(milliseconds=500)

# Division is exact or it fails; // rounds down.
assert Duration(days=1) / 2 == Duration(hours=12)
assert Duration(days=1) / Duration(hours=16) == Fraction(3, 2)
try:
    Duration(nanoseconds=7) / 2
except InexactError:
    pass
assert Duration(nanoseconds=7) // 2 == Duration(nanoseconds=3)

# Conversion is exact, and divmod gives whole units plus the rest.
assert Duration(hours=36).total(Unit.DAY) == Fraction(3, 2)
assert divmod(Duration(hours=50), Duration(days=1)) == (2, Duration(hours=2))
```

`decompose()` splits a duration into whole units. Negative values are split as
a sign and non-negative parts, so `-(1 year 2 days)` is never shown as
`-1 year + 358 days`. Nanoseconds are always the last part, so nothing is lost.

```python
parts = Duration(years=-1, days=-2).decompose()
assert parts.sign == -1
assert (parts[Unit.YEAR], parts[Unit.MONTH], parts[Unit.DAY]) == (1, 0, 2)

parts = Duration(days=10).decompose([Unit.WEEK, Unit.DAY])
assert (parts[Unit.WEEK], parts[Unit.DAY]) == (1, 3)
```

## Epochs and timestamps

An epoch is a named reference point. `Epoch(name)` starts a timeline; an epoch
derived with `shifted` lies on the same timeline. A timestamp is an offset from
an epoch. Offsets are elapsed amounts counted from 0: `at(years=25)` means
"25 years after", not "in year 25".

Root epochs are identified by their name: `Epoch("Q-Day")` created twice, or
loaded from a file, is the same epoch. Give unrelated timelines different
names. When you combine data from several sources, a prefix such as
`"echoes/Q-Day"` keeps them apart.

```python
from symtime import Epoch, UnrelatedEpochsError

q_day = Epoch("Q-Day")
founding = q_day.shifted("Founding", Duration(years=23))

event = q_day.at(years=25, months=3, days=12)
assert event.rebase(founding).offset == Duration(years=2, months=3, days=12)
assert event == event.rebase(founding)  # same point, other coordinates
assert event - founding.at() == Duration(years=2, months=3, days=12)
```

Timestamps on unrelated timelines are never equal, and SymTime refuses to order
or subtract them:

```python
departure = Epoch("Departure")
assert q_day.at() != departure.at()
try:
    q_day.at() < departure.at()
except UnrelatedEpochsError:
    pass
```

## Linking independent timelines

When you learn how two independent timelines relate, record it in an
`EpochGraph`. A graph is immutable; `link(a, b, offset)` returns a new one that
knows `b = a + offset`. A link that contradicts what is already known raises
`InconsistentLinkError`.

```python
from symtime import EpochGraph, InconsistentLinkError

graph = EpochGraph().link(q_day, departure, Duration(years=-5))

assert graph.rebase(departure.at(), q_day) == q_day.at(years=-5)
assert graph.between(q_day.at(), departure.at()) == Duration(years=-5)
assert graph.compare(departure.at(), q_day.at()) == -1

try:
    graph.link(q_day, departure, Duration(years=-4))
except InconsistentLinkError:
    pass
```

Links never change how timestamps compare on their own: cross-timeline
operations always go through the graph. That keeps sets and dicts of
timestamps valid when you learn something new.

## Storing values

`str()` gives canonical text, which `parse` reads back exactly. Each duration
has exactly one canonical string:

```
[+-]Y:MM:DD:hh:mm:ss.nnnnnnnnn
```

Years are unbounded; the other fields are elapsed amounts (months 00-11,
days 00-29). The shape is deliberately not ISO 8601, so date parsers reject it
instead of reading it as a Gregorian date.

```python
from symtime import Timestamp

d = Duration(years=25, months=3, days=12, hours=4, minutes=5, seconds=6, nanoseconds=7)
assert str(d) == "+25:03:12:04:05:06.000000007"
assert Duration.parse(str(d)) == d

text = str(founding.at(years=2))
assert text == "+2:00:00:00:00:00.000000000@Founding"
assert Timestamp.parse(text, [q_day, founding]) == q_day.at(years=25)
```

A timestamp's canonical text is unique for its epoch, not for the point in
time: the same point written against another epoch gives a different string.
Rebase first if you need one string per point.

```python
assert str(q_day.at(years=25)) == "+25:00:00:00:00:00.000000000@Q-Day"
assert q_day.at(years=25) == founding.at(years=2)  # same point, different text
assert str(founding.at(years=2).rebase(q_day)) == str(q_day.at(years=25))
```

Epochs and links are stored as JSON. Offsets are canonical text, never JSON
numbers, which many parsers round above 2^53. Loading checks the document
strictly and re-checks every link.

```python
from symtime import dump_epochs, load_epochs

document = dump_epochs([founding], graph)
epochs, loaded = load_epochs(document)
assert epochs["Founding"] == founding
assert loaded.rebase(epochs["Departure"].at(), epochs["Q-Day"]) == q_day.at(years=-5)
```

## Formatting for people

`format` is for display only; store values with `str()`. Directives:

| Directive | Meaning |
|---|---|
| `%Y` `%m` `%d` | years, months, days elapsed (from 0) |
| `%1Y` `%1m` `%1d` | the same, counted from 1 |
| `%H` `%M` `%S` | hours, minutes, seconds |
| `%f` | nanoseconds within the second, 9 digits |
| `%s` | `-` when negative |
| `%E` | the era label |
| `%%` | a literal `%` |

An `Era` names the two sides of an epoch. Counted from 1, the year just before
the epoch is year 1 of the earlier era, and there is no year zero. A negative
value needs `%s` or `%E`, otherwise `format` refuses it.

```python
from symtime import Era

bq_aq = Era(before="BQ", after="AQ")  # Before / After Q-Day
assert event.format("%1Y-%1m-%1d %E", bq_aq) == "26-04-13 AQ"
assert q_day.at(nanoseconds=-1).format("year %1Y %E", bq_aq) == "year 1 BQ"
assert Duration(days=-2).format("%s%d days") == "-02 days"
```

## Out of scope

Gregorian calendar conversion, astronomy, clock synchronization, relativity,
time zones, localization, and uncertain offsets between epochs.

## Limits

Values have no size limit, but turning an `int` of more than 4,300 digits into
text is refused by Python itself (`sys.set_int_max_str_digits`). That is about
10^4,280 years.

## License

MIT
