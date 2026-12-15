from hypothesis import given
from hypothesis import strategies as st

from symtime import (
    Duration,
    Epoch,
    EpochGraph,
    InconsistentLinkError,
    Unit,
    dump_epochs,
    load_epochs,
)

# Up to about 10^40 years either way, with nanosecond detail.
nanoseconds = st.integers(min_value=-(10**60), max_value=10**60)
durations = st.builds(lambda ns: Duration(nanoseconds=ns), nanoseconds)
unit_sets = st.sets(st.sampled_from(list(Unit)))


@given(durations)
def test_canonical_text_round_trips(d: Duration) -> None:
    assert Duration.parse(str(d)) == d


@given(durations, unit_sets)
def test_decomposition_recomposes_and_every_part_is_in_range(d: Duration, units: set[Unit]) -> None:
    decomposition = d.decompose(units)
    total = sum(quantity * unit.nanoseconds for unit, quantity in decomposition.parts)
    assert decomposition.sign * total == d.total_nanoseconds
    # Every part below the largest is smaller than one of the unit above it.
    for (larger, _), (unit, quantity) in zip(
        decomposition.parts, decomposition.parts[1:], strict=False
    ):
        assert 0 <= quantity * unit.nanoseconds < larger.nanoseconds


@given(durations, durations.filter(bool))
def test_divmod_identity(a: Duration, b: Duration) -> None:
    quotient, remainder = divmod(a, b)
    assert b * quotient + remainder == a
    assert quotient == a // b
    assert remainder == a % b


@given(durations, durations, durations)
def test_rebase_round_trips_and_keeps_the_point(
    epoch_offset: Duration, other_offset: Duration, at: Duration
) -> None:
    root = Epoch("Root")
    a = root.shifted("A", epoch_offset)
    b = root.shifted("B", other_offset)
    t = a.at(nanoseconds=at.total_nanoseconds)
    moved = t.rebase(b)
    assert moved == t
    assert hash(moved) == hash(t)
    assert moved.rebase(a).offset == t.offset
    assert moved - t == Duration()


@given(st.lists(durations, min_size=1, max_size=6))
def test_graph_accepts_implied_offsets_and_rejects_anything_else(offsets: list[Duration]) -> None:
    roots = [Epoch(f"R{i}") for i in range(len(offsets) + 1)]
    graph = EpochGraph()
    for i, offset in enumerate(offsets):
        graph = graph.link(roots[i], roots[i + 1], offset)
    implied = sum(offsets, Duration())
    assert graph.between(roots[0].at(), roots[-1].at()) == implied
    assert graph.link(roots[0], roots[-1], implied).links == graph.links
    try:
        graph.link(roots[0], roots[-1], implied + Duration(nanoseconds=1))
    except InconsistentLinkError:
        pass
    else:
        raise AssertionError("contradicting link was accepted")


@given(st.lists(durations, min_size=1, max_size=5), durations)
def test_json_round_trips(chain: list[Duration], link_offset: Duration) -> None:
    epoch = Epoch("Root")
    for i, offset in enumerate(chain):
        epoch = epoch.shifted(f"E{i}", offset)
    other = Epoch("Other")
    graph = EpochGraph().link(epoch, other, link_offset)
    text = dump_epochs([epoch], graph)
    epochs, loaded = load_epochs(text)
    assert epochs[epoch.name] == epoch
    assert loaded.links == graph.links
    assert dump_epochs(epochs.values(), loaded) == text
