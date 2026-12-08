"""The document store behaves the same in memory and on Firestore (emulator)."""

import asyncio
from datetime import date

import pytest

from app.core.documents import Documents, Tx, dump, load
from app.features.hotel_details.repository import PhotoRecord


async def test_reads_writes_and_queries(any_documents: Documents) -> None:
    docs = any_documents
    await docs.set("things/a", {"n": 1, "tags": ["x"], "city": "Goa"})
    await docs.set("things/b", {"n": 2, "tags": ["y"], "city": "Goa"})
    await docs.set("things/c", {"n": 3, "city": "Pune"})
    await docs.set("other/a/things/d", {"n": 4, "city": "Goa"})

    assert await docs.get("things/a") == {"n": 1, "tags": ["x"], "city": "Goa"}
    assert await docs.get("things/zzz") is None
    assert await docs.get_many(["things/b", "things/zzz", "things/a"]) == [
        {"n": 2, "tags": ["y"], "city": "Goa"},
        None,
        {"n": 1, "tags": ["x"], "city": "Goa"},
    ]

    goa = await docs.query("things", where=[("city", "==", "Goa")])
    assert sorted(d.id for d in goa) == ["a", "b"]
    group = await docs.query("things", where=[("city", "==", "Goa")], group=True)
    assert sorted(d.id for d in group) == ["a", "b", "d"]
    assert [d.parent_id() for d in group if d.id == "d"] == ["a"]
    newest = await docs.query("things", order_by="n", descending=True, limit=2)
    assert [d.id for d in newest] == ["c", "b"]
    assert [d.id for d in await docs.query("things", where=[("n", "in", [1, 3])])] == ["a", "c"]
    tagged = await docs.query("things", where=[("tags", "array_contains", "y")])
    assert [d.id for d in tagged] == ["b"]

    await docs.merge("things/a", {"n": 10})
    assert await docs.get("things/a") == {"n": 10, "tags": ["x"], "city": "Goa"}
    assert await docs.create("things/a", {"n": 0}) is False
    assert await docs.create("things/new", {"n": 0}) is True

    await docs.set("things/a/sub/1", {"n": 1})
    await docs.delete_tree("things/a")
    assert await docs.get("things/a") is None and await docs.get("things/a/sub/1") is None
    await docs.delete("things/b")
    assert await docs.get("things/b") is None
    assert await docs.write_many((f"many/{i}", {"i": i}) for i in range(5)) == 5
    assert len(await docs.query("many")) == 5


async def test_transactions_are_all_or_nothing(any_documents: Documents) -> None:
    docs = any_documents
    await docs.set("counters/a", {"n": 0})

    async def bump_then_fail(tx: Tx) -> None:
        current = await tx.get("counters/a")
        assert current is not None
        tx.set("counters/a", {"n": current["n"] + 1})
        tx.set("counters/b", {"n": 1})
        raise ValueError("changed my mind")

    with pytest.raises(ValueError):
        await docs.run(bump_then_fail)
    assert await docs.get("counters/a") == {"n": 0}
    assert await docs.get("counters/b") is None


async def test_concurrent_transactions_never_oversell(any_documents: Documents) -> None:
    docs = any_documents
    await docs.set("stock/room", {"left": 1})
    sold: list[int] = []

    async def take(n: int) -> None:
        async def attempt(tx: Tx) -> bool:
            current = await tx.get("stock/room")
            assert current is not None
            if current["left"] < 1:
                return False
            tx.merge("stock/room", {"left": current["left"] - 1})
            return True

        if await docs.run(attempt):
            sold.append(n)

    await asyncio.gather(*(take(n) for n in range(5)))
    assert len(sold) == 1
    assert await docs.get("stock/room") == {"left": 0}


async def test_memory_transactions_read_before_writing() -> None:
    from app.core.documents import MemoryDocuments

    docs = MemoryDocuments()

    async def wrong_order(tx: Tx) -> None:
        tx.set("a/1", {})
        await tx.get("a/2")

    with pytest.raises(RuntimeError):
        await docs.run(wrong_order)


def test_records_round_trip() -> None:
    from dataclasses import dataclass

    @dataclass(frozen=True)
    class Thing:
        day: date
        photos: tuple[PhotoRecord, ...]
        nights: dict[date, int]

    thing = Thing(date(2026, 12, 9), (PhotoRecord("a.png", "A"),), {date(2026, 12, 9): 2})
    data = dump(thing)
    assert data == {
        "day": "2026-12-09",
        "photos": [{"image": "a.png", "caption": "A"}],
        "nights": {"2026-12-09": 2},
    }
    assert load(Thing, data) == thing
