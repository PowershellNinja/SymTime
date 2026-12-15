# SymTime - Python Temporal Arithmetic Library

## 1. Objective

Implement a standalone, open-source Python library for continuous, deterministic, epoch-independent temporal measurement and arithmetic.

SymTime separates three traditionally interconnected concepts:

- Temporal measurement.
- Temporal reference systems.
- Astronomical cycles.

The library is inspired by the temporal standard introduced by Sym in *Echoes of the Last Light*, but must be generally applicable and independent of its fictional origins.

What SymTime adds over plain integers or `datetime.timedelta` is exact arithmetic without limits, and timelines that refuse to compare points whose relation is unknown. The README leads with that, not with the 360-day year.

## 2. Temporal Units

All units have immutable durations.

| Unit | Definition |
|---|---|
| Nanosecond | Base representation |
| Microsecond | 1,000 nanoseconds |
| Millisecond | 1,000 microseconds |
| Second | 1,000 milliseconds |
| Minute | 60 seconds |
| Hour | 60 minutes |
| Day | 24 hours |
| Week | 7 days |
| Month | 30 days |
| Year | 12 months / 360 days |

Weeks are independent units of duration and do not constitute structural subdivisions of months or years.

There are no leap seconds, leap days, leap years, time zones, daylight saving adjustments or astronomical dependencies.

A SymTime year is 360 days, not a solar year. The README must state this prominently.

## 3. Core Principles

- Store temporal values internally as arbitrary-precision integer nanoseconds.
- Support positive, negative and zero temporal values.
- Never use floating-point arithmetic, internally or at the API boundary: inputs accept `int` and `fractions.Fraction`; `float` is rejected with `TypeError`.
- All unit conversions must be deterministic.
- Conversion to whole units must preserve any remainder when exact representation is required.
- No mandatory global epoch.
- No arbitrary minimum or maximum date.
- Zero runtime dependencies.

## 4. Coordinates and Sign

- **Elapsed coordinates, counted from 0.** All coordinates are elapsed amounts since an epoch. The first day after an epoch is day 0 of month 0 of year 0. Counting from 1 (ordinal form) is a formatting option only (section 7).
- **Sign-magnitude decomposition.** A negative value decomposes into a sign and non-negative fields: `-(1 year 2 days)` is sign `-`, 1 year, 0 months, 2 days. It is never floored into `-1 year + 358 days`.
- Floor division and modulo (`//`, `%`, `divmod`) keep Python's floor semantics, like `int`. They are arithmetic, not decomposition, and are documented as distinct.

## 5. Core Types

### Duration

A signed interval of time, independent of any temporal reference point.

Construction:

- From any combination of the units in section 2 as keyword arguments, each an `int` or `Fraction`.
- If the total is not a whole number of nanoseconds, raise `ValueError`.

Arithmetic (`D` = Duration):

| Operation | Result |
|---|---|
| `D + D`, `D - D`, `-D`, `abs(D)` | Duration |
| `D * int`, `int * D` | Duration |
| `D * Fraction`, `D / int` | Duration if the result is a whole number of nanoseconds, otherwise `InexactError` (a `ValueError`) |
| `D // int` | Duration, floored |
| `D / D` | exact `Fraction` |
| `D // D` | `int` |
| `D % D` | Duration |
| `divmod(D, D)` | `(int, Duration)` |
| `D * float`, `D / float` | `TypeError` |

Other required capabilities:

- Comparison, equality, hashing, truthiness (non-zero).
- Conversion: `total(unit)` returns an exact `Fraction`; whole units plus remainder come from `divmod`.
- Normalized decomposition (section 4) into a chosen subset of units, defaulting to years, months, days, hours, minutes, seconds. Nanoseconds are always included as the last field, so decomposition is lossless.
- String formatting and parsing (sections 6 and 7).

### Epoch

An arbitrary, named temporal reference point.

- **Root epoch:** `Epoch(name)`. Root epochs are identified by name: two `Epoch("Q-Day")` objects are the same epoch. This keeps saved text and JSON readable, and an epoch created again by name matches itself after loading. The cost: unrelated timelines must use different names; the README says so.
- **Derived epoch:** `epoch.shifted(name, duration)` creates an epoch on the same timeline as its parent.
- An epoch's identity is its name, its root and its offset from that root.
- Two epochs are **related** if they share a root. This relation is intrinsic and never changes.

### Timestamp

A point in time relative to an epoch.

- Construction: `Timestamp(epoch, duration)`, or `epoch.at(**units)`.
- `T + D`, `T - D` give a Timestamp on the same epoch.
- `T - T` gives a Duration if the timestamps are related, otherwise `UnrelatedEpochsError`.
- `==` is True when both share a root and denote the same point. Between unrelated timestamps, `==` is False and never raises.
- `<`, `<=`, `>`, `>=` between unrelated timestamps raise `UnrelatedEpochsError` (a `TypeError`).
- The hash is computed from (root, offset from root), consistent with `==`.
- `rebase(epoch)` re-expresses the timestamp against a related epoch without changing the point in time. For an unrelated epoch it raises `UnrelatedEpochsError`.

Operations between unrelated epochs must not silently assume a common reference point.

### EpochGraph

Offsets between independent roots, discovered after the fact, are known facts held outside the epochs.

- `EpochGraph` is an immutable value. `graph.link(a, b, offset)` returns a new graph that records `b = a + offset`.
- If the new link contradicts an existing path between `a` and `b` (the offsets along the path sum to a different value), it raises `InconsistentLinkError`. If it agrees, the link is accepted without effect. Offsets are exact integers, so this check is exact equality.
- Cross-root operations go through the graph explicitly: `graph.rebase(t, epoch)`, `graph.between(t1, t2)` (Duration), `graph.compare(t1, t2)` (-1, 0, 1). They raise `UnrelatedEpochsError` when no path exists.
- Links never change `Timestamp` equality, hashing or ordering. Otherwise linking would change the equality of existing objects and corrupt the sets and dicts that hold them.

## 6. Example API

The following is illustrative rather than prescriptive:

```python
from symtime import Duration, Epoch, EpochGraph

assert Duration(years=1) == Duration(days=360)
assert Duration(months=12) == Duration(years=1)

q_day = Epoch("Q-Day")
founding = q_day.shifted("Founding", Duration(years=23))

event = q_day.at(years=25, months=3, days=12)
assert event == event.rebase(founding)
assert event.rebase(founding) - founding.at() == Duration(years=2, months=3, days=12)

other = Epoch("Departure")                  # an independent root
graph = EpochGraph().link(q_day, other, Duration(years=-5))
graph.rebase(event, other)                  # explicit, via a known offset
```

Rebasing must change only the temporal coordinates, never the represented point in time.

## 7. Serialization and Formatting

### Canonical text (lossless)

Duration: `[+-]Y:MM:DD:hh:mm:ss.nnnnnnnnn`

- The sign is mandatory; zero is `+`.
- Years are decimal, unpadded and unbounded.
- The other fields have fixed widths of 2 digits and count elapsed amounts from 0: months 00-11, days 00-29, hours 00-23, minutes 00-59, seconds 00-59.
- The fraction always has exactly 9 digits (nanoseconds).
- Each value has exactly one canonical string. The parser is strict and rejects anything else.
- Values themselves are unbounded, but CPython refuses to convert integers of more than 4,300 digits to or from text (`sys.set_int_max_str_digits`). Text, and therefore JSON, inherits that limit (about 10^4280 years); raising it is left to the application.

| Value | Canonical text |
|---|---|
| zero | `+0:00:00:00:00:00.000000000` |
| 1 ns before | `-0:00:00:00:00:00.000000001` |
| 25y 3mo 12d 4h 5m 6s 7ns | `+25:03:12:04:05:06.000000007` |

Timestamp: `<duration text>@<epoch name>`, for example `+25:03:12:00:00:00.000000000@Q-Day`. Parsing splits at the first `@`, since duration text never contains one.

A timestamp's canonical text is unique relative to its epoch, not per point in time: equal timestamps on different epochs of one timeline have different strings. Rebasing to a chosen epoch gives one string per point.

Design notes:

- Not a plain digit run (`YYYYMMDDhhmmss`): years are unbounded, so the year boundary would have to be found from the right.
- Not ISO 8601: `+0025-03-12T04:05:06` is a valid ISO 8601 expanded-year date, and Gregorian parsers would accept it with a different meaning. This format is rejected by them.

### Epochs and links (JSON)

```json
{
  "format": "symtime/1",
  "epochs": [
    {"name": "Q-Day"},
    {"name": "Founding", "parent": "Q-Day", "offset": "+23:00:00:00:00:00.000000000"}
  ],
  "links": [
    {"from": "Q-Day", "to": "Departure", "offset": "-5:00:00:00:00:00.000000000"}
  ]
}
```

- Epoch names are unique within a document; a duplicate is an error.
- Offsets are stored as canonical duration text, never as JSON numbers, which many parsers truncate above 2^53.
- Loading a document re-checks link consistency.

### Human-readable formatting

- Format strings with a small, documented directive set: each field in elapsed form (from 0) and ordinal form (from 1), plus nanosecond and sub-second directives.
- An era replaces the sign with a label for each side of the epoch, for example `Era(before="BQ", after="AQ")`. Together with ordinal years and sign-magnitude decomposition, the year just before the epoch is year 1 BQ, and there is no year zero.
- BQ/AQ may be demonstrated as an example, but must not be hardcoded into the library.

## 8. Out of Scope

- Gregorian calendar interoperability.
- Astronomical calculations.
- Physical clock synchronization.
- Relativistic time transformations.
- Localization.
- Time zone management.
- Uncertain or approximate offsets between epochs.

These may eventually be implemented as independent extensions without compromising the core mathematical model.

## 9. Deliverables

- Installable Python package, requiring CPython 3.13 or later (`requires-python = ">=3.13"`).
- Packaging via `pyproject.toml` with the `hatchling` build backend.
- Full type annotations and a `py.typed` marker.
- Public API documentation as docstrings, plus a README with conceptual explanations and practical examples. Examples come from passing tests.
- Unit tests covering arithmetic, normalization, negative values, precision, large values, serialization, epoch rebasing and link consistency.
- Property tests (Hypothesis, development dependency only) for: rebase round trips, decompose/recompose, `parse(format(x)) == x`, and consistency of `==` with `hash`.
- GitHub Actions: tests, `mypy --strict` and `ruff check` on every supported Python version.
- Release to PyPI through GitHub Actions trusted publishing (no stored API token).

Prioritize mathematical correctness, simplicity, API consistency and maintainability over feature count.

## 10. Guiding Philosophy

Time is a measurement. A calendar is a convention.

The choice of a temporal origin must never dictate how temporal distances are measured.
