import json
import sys

import pytest

from symtime import (
    Duration,
    Epoch,
    EpochGraph,
    InconsistentLinkError,
    dump_epochs,
    load_epochs,
)

Q_DAY = Epoch("Q-Day")
FOUNDING = Q_DAY.shifted("Founding", Duration(years=23))
LATER = FOUNDING.shifted("Later", Duration(days=-1, nanoseconds=-7))
DEPARTURE = Epoch("Departure")
GRAPH = EpochGraph().link(Q_DAY, DEPARTURE, Duration(years=-5))


def doc(epochs: list[dict[str, str]], links: list[dict[str, str]] | None = None) -> str:
    return json.dumps({"format": "symtime/1", "epochs": epochs, "links": links or []})


class TestDump:
    def test_document_shape(self) -> None:
        data = json.loads(dump_epochs([FOUNDING], GRAPH))
        assert data == {
            "format": "symtime/1",
            "epochs": [
                {"name": "Departure"},
                {"name": "Q-Day"},
                {
                    "name": "Founding",
                    "parent": "Q-Day",
                    "offset": "+23:00:00:00:00:00.000000000",
                },
            ],
            "links": [
                {"from": "Q-Day", "to": "Departure", "offset": "-5:00:00:00:00:00.000000000"}
            ],
        }

    def test_ancestors_and_linked_epochs_are_included(self) -> None:
        epochs, _ = load_epochs(dump_epochs([LATER], GRAPH))
        assert set(epochs) == {"Q-Day", "Founding", "Later", "Departure"}

    def test_output_does_not_depend_on_input_order(self) -> None:
        assert dump_epochs([LATER, DEPARTURE, Q_DAY]) == dump_epochs([Q_DAY, LATER, DEPARTURE])

    def test_output_does_not_depend_on_link_order(self) -> None:
        third = Epoch("Third")
        one = GRAPH.link(Q_DAY, third, Duration(days=1))
        other = EpochGraph().link(Q_DAY, third, Duration(days=1)).link(
            Q_DAY, DEPARTURE, Duration(years=-5)
        )
        assert dump_epochs([Q_DAY], one) == dump_epochs([Q_DAY], other)

    def test_two_different_epochs_with_one_name_are_rejected(self) -> None:
        twin = DEPARTURE.shifted("Founding", Duration(days=1))
        with pytest.raises(ValueError):
            dump_epochs([FOUNDING, twin])

    def test_the_same_epoch_twice_is_fine(self) -> None:
        same = Q_DAY.shifted("Founding", Duration(years=23))
        epochs, _ = load_epochs(dump_epochs([FOUNDING, same]))
        assert set(epochs) == {"Q-Day", "Founding"}

    def test_one_epoch_reached_by_two_derivations_is_rejected(self) -> None:
        # Equal epochs, but each would write a different parent: refuse rather than pick one.
        shortcut = Q_DAY.shifted("Later", LATER.offset_from_root)
        assert shortcut == LATER
        with pytest.raises(ValueError):
            dump_epochs([LATER, shortcut])


class TestRoundTrip:
    def test_epochs_and_links_survive(self) -> None:
        epochs, graph = load_epochs(dump_epochs([LATER], GRAPH))
        assert epochs["Later"] == LATER
        assert epochs["Founding"] == FOUNDING
        assert graph.links == GRAPH.links
        assert graph.rebase(epochs["Departure"].at(), epochs["Q-Day"]) == Q_DAY.at(years=-5)

    def test_dump_load_dump_is_identical(self) -> None:
        text = dump_epochs([LATER], GRAPH)
        epochs, graph = load_epochs(text)
        assert dump_epochs(epochs.values(), graph) == text

    def test_chains_deeper_than_the_recursion_limit(self) -> None:
        epoch = Q_DAY
        for i in range(sys.getrecursionlimit() + 100):
            epoch = epoch.shifted(f"E{i}", Duration(days=1))
        epochs, _ = load_epochs(dump_epochs([epoch]))
        assert epochs[epoch.name] == epoch

    def test_offsets_beyond_float_precision_are_exact(self) -> None:
        far = Q_DAY.shifted("Far", Duration(years=10**30, nanoseconds=1))
        epochs, _ = load_epochs(dump_epochs([far]))
        assert epochs["Far"].offset == Duration(years=10**30, nanoseconds=1)

    def test_no_graph_means_an_empty_graph(self) -> None:
        _, graph = load_epochs(dump_epochs([Q_DAY]))
        assert graph.links == ()

    def test_parents_may_come_after_children(self) -> None:
        text = doc(
            [
                {"name": "Founding", "parent": "Q-Day", "offset": "+23:00:00:00:00:00.000000000"},
                {"name": "Q-Day"},
            ]
        )
        epochs, _ = load_epochs(text)
        assert epochs["Founding"] == FOUNDING


ROOT = {"name": "Q-Day"}
ZERO = "+0:00:00:00:00:00.000000000"


class TestLoadRejects:
    @pytest.mark.parametrize(
        "text",
        [
            "not json",
            "[]",
            json.dumps({"format": "symtime/2", "epochs": [], "links": []}),
            json.dumps({"epochs": [], "links": []}),
            json.dumps({"format": "symtime/1", "epochs": [], "links": [], "extra": 1}),
            json.dumps({"format": "symtime/1", "epochs": {}, "links": []}),
            '{"format": "symtime/1", "format": "symtime/1", "epochs": [], "links": []}',
            doc([{"name": "Q-Day", "colour": "red"}]),
            doc([{"name": 5}]),  # type: ignore[dict-item]
            doc([{"name": ""}]),
            doc([ROOT, ROOT]),
            doc([{"name": "Q-Day", "offset": ZERO}]),
            doc([{"name": "A", "parent": "Missing", "offset": ZERO}]),
            doc(
                [
                    {"name": "A", "parent": "B", "offset": ZERO},
                    {"name": "B", "parent": "A", "offset": ZERO},
                ]
            ),
            doc([ROOT, {"name": "A", "parent": "Q-Day"}]),
            doc([ROOT, {"name": "A", "parent": "Q-Day", "offset": 5}]),  # type: ignore[dict-item]
            doc([ROOT, {"name": "A", "parent": "Q-Day", "offset": "+00:00:00:00:00:00.000000000"}]),
            doc([ROOT], [{"from": "Q-Day", "to": "Missing", "offset": ZERO}]),
            doc([ROOT], [{"from": "Q-Day", "to": "Q-Day", "offset": ZERO, "extra": ZERO}]),
            '{"format": "symtime/1", "epochs": [], "links": []} trailing',
        ],
    )
    def test_malformed_documents(self, text: str) -> None:
        with pytest.raises(ValueError):
            load_epochs(text)

    def test_inconsistent_links_are_rechecked(self) -> None:
        text = doc(
            [ROOT, {"name": "Departure"}],
            [
                {"from": "Q-Day", "to": "Departure", "offset": "-5:00:00:00:00:00.000000000"},
                {"from": "Q-Day", "to": "Departure", "offset": "-4:00:00:00:00:00.000000000"},
            ],
        )
        with pytest.raises(InconsistentLinkError):
            load_epochs(text)

    def test_load_requires_a_string(self) -> None:
        with pytest.raises(TypeError):
            load_epochs(b"{}")  # type: ignore[arg-type]
