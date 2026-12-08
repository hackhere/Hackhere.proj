"""One small document-store interface for everything the API keeps, with two versions:
Firestore (`app/integrations/firebase/documents.py`) and this process's memory.

Business rules are written once against `Documents`; `DATA_STORE` picks the version.
The memory version follows Firestore's rules where they matter for correctness:

- a transaction reads everything before it writes anything, and either all of its
  writes land or none do;
- transactions never interleave, so two of them can't both take the last room;
- queries match on a collection (or, with `group=True`, every collection of that name).

Paths look like Firestore's: `bookings/bkg_x`, `hotels/htl_x/rooms/rm_y`. Values are
JSON-like: strings, numbers, booleans, None, lists and dicts. Dates and times are kept
as ISO strings (`dump` does this), so both versions store exactly the same data.
"""

import asyncio
import copy
from collections.abc import Awaitable, Callable, Iterable, Sequence
from dataclasses import dataclass
from typing import Any, Protocol, TypeVar

from pydantic import TypeAdapter

Data = dict[str, Any]
T = TypeVar("T")

# (field, operator, value). Operators: == != < <= > >= in array_contains
Filter = tuple[str, str, Any]


@dataclass(frozen=True)
class Doc:
    path: str
    data: Data

    @property
    def id(self) -> str:
        return self.path.rsplit("/", 1)[-1]

    def parent_id(self, levels: int = 1) -> str:
        """The ID `levels` documents up: for `hotels/h/rooms/r`, parent_id() is `h`."""
        return self.path.split("/")[-1 - 2 * levels]


class Tx(Protocol):
    """A transaction. Every read must come before the first write."""

    async def get(self, path: str) -> Data | None: ...

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]:
        """In the order given."""
        ...

    def set(self, path: str, data: Data) -> None: ...

    def merge(self, path: str, fields: Data) -> None:
        """Sets these fields, keeping the others; creates the document if needed."""
        ...

    def delete(self, path: str) -> None: ...


class Documents(Protocol):
    async def get(self, path: str) -> Data | None: ...

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]: ...

    async def set(self, path: str, data: Data) -> None: ...

    async def merge(self, path: str, fields: Data) -> None: ...

    async def create(self, path: str, data: Data) -> bool:
        """Writes the document unless it exists; False if it did."""
        ...

    async def delete(self, path: str) -> None: ...

    async def delete_tree(self, path: str) -> None:
        """A document or collection and everything under it."""
        ...

    async def query(
        self,
        collection: str,
        *,
        where: Sequence[Filter] = (),
        group: bool = False,
        order_by: str | None = None,
        descending: bool = False,
        limit: int | None = None,
    ) -> list[Doc]: ...

    async def write_many(self, items: Iterable[tuple[str, Data]]) -> int:
        """Sets many documents in batches (not one transaction). Returns the count."""
        ...

    async def run(self, fn: Callable[[Tx], Awaitable[T]]) -> T:
        """Runs `fn` as one transaction. Firestore may run it more than once when
        transactions collide, so `fn` must not change anything outside `tx`."""
        ...


# Records <-> documents


_adapters: dict[Any, TypeAdapter[Any]] = {}


def _adapter(cls: Any) -> TypeAdapter[Any]:
    adapter = _adapters.get(cls)
    if adapter is None:
        adapter = _adapters[cls] = TypeAdapter(cls)
    return adapter


def dump(record: Any) -> Data:
    """A dataclass as a document: dates and times become ISO strings."""
    data: Data = _adapter(type(record)).dump_python(record, mode="json")
    return data


def load[T](cls: type[T], data: Data) -> T:
    loaded: T = _adapter(cls).validate_python(data)
    return loaded


# Memory


def _parent(path: str) -> str:
    return path.rsplit("/", 1)[0] if "/" in path else ""


def _collection_id(path: str) -> str:
    return _parent(path).rsplit("/", 1)[-1]


def _deep_merge(base: Data, fields: Data) -> Data:
    merged = dict(base)
    for key, value in fields.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        else:
            merged[key] = value
    return merged


_MISSING = object()


def _matches(data: Data, field: str, op: str, value: Any) -> bool:
    actual = data.get(field, _MISSING)
    if actual is _MISSING:
        return False
    match op:
        case "==":
            return bool(actual == value)
        case "!=":
            return bool(actual != value)
        case "<":
            return bool(actual < value)
        case "<=":
            return bool(actual <= value)
        case ">":
            return bool(actual > value)
        case ">=":
            return bool(actual >= value)
        case "in":
            return actual in value
        case "array_contains":
            return isinstance(actual, list) and value in actual
    raise ValueError(f"Unsupported operator {op!r}")


class _MemoryTx:
    def __init__(self, docs: dict[str, Data]) -> None:
        self._docs = docs
        self._writes: list[tuple[str, str, Data | None]] = []

    def _read_check(self) -> None:
        if self._writes:
            raise RuntimeError("A transaction must read everything before it writes.")

    async def get(self, path: str) -> Data | None:
        self._read_check()
        found = self._docs.get(path)
        return copy.deepcopy(found) if found is not None else None

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]:
        return [await self.get(path) for path in paths]

    def set(self, path: str, data: Data) -> None:
        self._writes.append(("set", path, copy.deepcopy(data)))

    def merge(self, path: str, fields: Data) -> None:
        self._writes.append(("merge", path, copy.deepcopy(fields)))

    def delete(self, path: str) -> None:
        self._writes.append(("delete", path, None))

    def commit(self) -> None:
        for kind, path, data in self._writes:
            if kind == "set":
                assert data is not None
                self._docs[path] = data
            elif kind == "merge":
                assert data is not None
                self._docs[path] = _deep_merge(self._docs.get(path, {}), data)
            else:
                self._docs.pop(path, None)


class MemoryDocuments:
    """Kept in this process: lost on restart. For tests and quick local runs."""

    def __init__(self) -> None:
        self._docs: dict[str, Data] = {}
        self._lock = asyncio.Lock()

    async def get(self, path: str) -> Data | None:
        found = self._docs.get(path)
        return copy.deepcopy(found) if found is not None else None

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]:
        return [await self.get(path) for path in paths]

    async def set(self, path: str, data: Data) -> None:
        async with self._lock:
            self._docs[path] = copy.deepcopy(data)

    async def merge(self, path: str, fields: Data) -> None:
        async with self._lock:
            self._docs[path] = _deep_merge(self._docs.get(path, {}), copy.deepcopy(fields))

    async def create(self, path: str, data: Data) -> bool:
        async with self._lock:
            if path in self._docs:
                return False
            self._docs[path] = copy.deepcopy(data)
            return True

    async def delete(self, path: str) -> None:
        async with self._lock:
            self._docs.pop(path, None)

    async def delete_tree(self, path: str) -> None:
        async with self._lock:
            for key in [k for k in self._docs if k == path or k.startswith(path + "/")]:
                del self._docs[key]

    async def query(
        self,
        collection: str,
        *,
        where: Sequence[Filter] = (),
        group: bool = False,
        order_by: str | None = None,
        descending: bool = False,
        limit: int | None = None,
    ) -> list[Doc]:
        found = []
        for path, data in self._docs.items():
            in_collection = (
                _collection_id(path) == collection if group else _parent(path) == collection
            )
            if in_collection and all(_matches(data, f, op, v) for f, op, v in where):
                found.append(Doc(path, copy.deepcopy(data)))
        if order_by is not None:
            found = [d for d in found if order_by in d.data]
            found.sort(key=lambda d: (d.data[order_by], d.path), reverse=descending)
        else:
            found.sort(key=lambda d: d.path)
        return found[:limit] if limit is not None else found

    def put_all(self, items: Iterable[tuple[str, Data]]) -> None:
        """Writes documents without waiting: for filling a store before it's in use."""
        for path, data in items:
            self._docs[path] = copy.deepcopy(data)

    async def write_many(self, items: Iterable[tuple[str, Data]]) -> int:
        count = 0
        async with self._lock:
            for path, data in items:
                self._docs[path] = copy.deepcopy(data)
                count += 1
        return count

    async def run(self, fn: Callable[[Tx], Awaitable[T]]) -> T:
        async with self._lock:
            tx = _MemoryTx(self._docs)
            result = await fn(tx)
            tx.commit()
            return result
