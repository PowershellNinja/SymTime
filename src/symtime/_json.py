"""Lossless JSON for epochs and the links between them (format ``symtime/1``)."""

from __future__ import annotations

import json
from collections.abc import Iterable

from symtime._duration import Duration
from symtime._graph import EpochGraph
from symtime._timeline import Epoch

FORMAT = "symtime/1"

type _Entry = tuple[str, str | None, Duration]


def dump_epochs(epochs: Iterable[Epoch], graph: EpochGraph | None = None) -> str:
    """Serialize epochs, their ancestors, and the epochs and links of ``graph``.

    The output depends only on the epochs and the links the graph recorded,
    not on the order they were given or linked in. Offsets are canonical
    duration text, never JSON numbers.
    """
    graph = EpochGraph() if graph is None else graph
    entries: dict[str, _Entry] = {}

    def collect(epoch: Epoch | None) -> None:
        while epoch is not None:
            if not isinstance(epoch, Epoch):
                raise TypeError(f"expected Epoch, not {type(epoch).__name__}")
            entry = _entry(epoch)
            known = entries.setdefault(epoch.name, entry)
            if known != entry:
                raise ValueError(f"two different epochs are named {epoch.name!r}")
            epoch = epoch.parent

    for epoch in epochs:
        collect(epoch)
    for a, b, _ in graph.links:
        collect(a)
        collect(b)

    def depth(name: str) -> int:
        # A loop, not recursion: chains may be deeper than the recursion limit.
        steps = 0
        parent = entries[name][1]
        while parent is not None:
            steps += 1
            parent = entries[parent][1]
        return steps

    ordered = sorted(entries, key=lambda name: (depth(name), name))
    document = {
        "format": FORMAT,
        "epochs": [_epoch_json(entries[name]) for name in ordered],
        # Sorted, so graphs holding the same links write the same text.
        "links": [
            {"from": a.name, "to": b.name, "offset": str(offset)}
            for a, b, offset in sorted(
                graph.links, key=lambda link: (link[0].name, link[1].name, link[2])
            )
        ],
    }
    return json.dumps(document, indent=2)


def load_epochs(text: str) -> tuple[dict[str, Epoch], EpochGraph]:
    """Read a ``symtime/1`` document: epochs by name (in document order) and the graph.

    The document is checked strictly, and every link is checked for
    consistency again, so a document that contradicts itself is refused.
    """
    if not isinstance(text, str):
        raise TypeError(f"expected str, not {type(text).__name__}")
    data = json.loads(text, object_pairs_hook=_reject_duplicate_keys)
    document = _object(data, {"format", "epochs", "links"}, "document")
    if document["format"] != FORMAT:
        raise ValueError(f"unsupported format {document['format']!r}, expected {FORMAT!r}")

    specs: dict[str, tuple[str, Duration] | None] = {}
    for item in _list(document["epochs"], "epochs"):
        if isinstance(item, dict) and "parent" in item:
            entry = _object(item, {"name", "parent", "offset"}, "epoch")
            spec: tuple[str, Duration] | None = (
                _string(entry, "parent"),
                Duration.parse(_string(entry, "offset")),
            )
        else:
            entry = _object(item, {"name"}, "epoch")
            spec = None
        name = _string(entry, "name")
        if name in specs:
            raise ValueError(f"epoch {name!r} appears twice")
        specs[name] = spec

    built: dict[str, Epoch] = {}
    pending = list(specs)
    while pending:
        waiting = []
        for name in pending:
            spec = specs[name]
            if spec is None:
                built[name] = Epoch(name)
            elif spec[0] in built:
                built[name] = built[spec[0]].shifted(name, spec[1])
            elif spec[0] in specs:
                waiting.append(name)
            else:
                raise ValueError(f"epoch {name!r} has unknown parent {spec[0]!r}")
        if len(waiting) == len(pending):
            raise ValueError(f"epochs {waiting!r} derive from each other in a cycle")
        pending = waiting
    epochs = {name: built[name] for name in specs}

    graph = EpochGraph()
    for item in _list(document["links"], "links"):
        link = _object(item, {"from", "to", "offset"}, "link")
        ends = []
        for key in ("from", "to"):
            name = _string(link, key)
            if name not in epochs:
                raise ValueError(f"link refers to unknown epoch {name!r}")
            ends.append(epochs[name])
        graph = graph.link(ends[0], ends[1], Duration.parse(_string(link, "offset")))
    return epochs, graph


def _entry(epoch: Epoch) -> _Entry:
    parent = epoch.parent
    return (epoch.name, None if parent is None else parent.name, epoch.offset)


def _epoch_json(entry: _Entry) -> dict[str, str]:
    name, parent, offset = entry
    if parent is None:
        return {"name": name}
    return {"name": name, "parent": parent, "offset": str(offset)}


def _reject_duplicate_keys(pairs: list[tuple[str, object]]) -> dict[str, object]:
    result: dict[str, object] = {}
    for key, value in pairs:
        if key in result:
            raise ValueError(f"duplicate key {key!r}")
        result[key] = value
    return result


def _object(value: object, keys: set[str], what: str) -> dict[str, object]:
    if not isinstance(value, dict):
        raise ValueError(f"{what} must be a JSON object")
    if set(value) != keys:
        raise ValueError(f"{what} must have exactly the keys {sorted(keys)}, not {sorted(value)}")
    return value


def _list(value: object, what: str) -> list[object]:
    if not isinstance(value, list):
        raise ValueError(f"{what} must be a JSON array")
    return value


def _string(entry: dict[str, object], key: str) -> str:
    value = entry[key]
    if not isinstance(value, str):
        raise ValueError(f"{key!r} must be a string, not {type(value).__name__}")
    return value
