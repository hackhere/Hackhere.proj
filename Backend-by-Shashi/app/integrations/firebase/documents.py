"""The document store on Firestore (see `app/core/documents.py`)."""

from collections.abc import Awaitable, Callable, Iterable, Sequence
from typing import Any, TypeVar

from google.api_core.exceptions import AlreadyExists
from google.cloud.firestore import AsyncClient, AsyncTransaction, FieldFilter, Query
from google.cloud.firestore_v1.async_transaction import async_transactional

from app.core.documents import Data, Doc, Filter, Tx

T = TypeVar("T")

BATCH_LIMIT = 400  # Firestore allows 500 writes per batch

_OPERATORS = {"array_contains": "array_contains"}


class _FirestoreTx:
    def __init__(self, db: AsyncClient, transaction: AsyncTransaction) -> None:
        self._db = db
        self._t = transaction

    async def get(self, path: str) -> Data | None:
        snapshot = await self._db.document(path).get(transaction=self._t)
        return snapshot.to_dict() if snapshot.exists else None

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]:
        if not paths:
            return []
        refs = [self._db.document(path) for path in paths]
        found: dict[str, Data] = {}
        async for snapshot in self._db.get_all(refs, transaction=self._t):
            if snapshot.exists:
                found[snapshot.reference.path] = snapshot.to_dict() or {}
        return [found.get(path) for path in paths]

    def set(self, path: str, data: Data) -> None:
        self._t.set(self._db.document(path), data)

    def merge(self, path: str, fields: Data) -> None:
        self._t.set(self._db.document(path), fields, merge=True)

    def delete(self, path: str) -> None:
        self._t.delete(self._db.document(path))


class FirestoreDocuments:
    def __init__(self, db: AsyncClient) -> None:
        self.db = db

    async def get(self, path: str) -> Data | None:
        snapshot = await self.db.document(path).get()
        return snapshot.to_dict() if snapshot.exists else None

    async def get_many(self, paths: Sequence[str]) -> list[Data | None]:
        if not paths:
            return []
        found: dict[str, Data] = {}
        async for snapshot in self.db.get_all([self.db.document(p) for p in paths]):
            if snapshot.exists:
                found[snapshot.reference.path] = snapshot.to_dict() or {}
        return [found.get(path) for path in paths]

    async def set(self, path: str, data: Data) -> None:
        await self.db.document(path).set(data)

    async def merge(self, path: str, fields: Data) -> None:
        await self.db.document(path).set(fields, merge=True)

    async def create(self, path: str, data: Data) -> bool:
        try:
            await self.db.document(path).create(data)
        except AlreadyExists:
            return False
        return True

    async def delete(self, path: str) -> None:
        await self.db.document(path).delete()

    async def delete_tree(self, path: str) -> None:
        if path.count("/") % 2 == 0:  # a collection
            await self.db.recursive_delete(self.db.collection(path))
        else:
            ref = self.db.document(path)
            await self.db.recursive_delete(ref)
            await ref.delete()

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
        query: Any = (
            self.db.collection_group(collection) if group else self.db.collection(collection)
        )
        for field, op, value in where:
            query = query.where(filter=FieldFilter(field, _OPERATORS.get(op, op), value))
        if order_by is not None:
            direction = Query.DESCENDING if descending else Query.ASCENDING
            query = query.order_by(order_by, direction=direction)
        if limit is not None:
            query = query.limit(limit)
        return [Doc(s.reference.path, s.to_dict() or {}) async for s in query.stream()]

    async def write_many(self, items: Iterable[tuple[str, Data]]) -> int:
        batch, count = self.db.batch(), 0
        for path, data in items:
            batch.set(self.db.document(path), data)
            count += 1
            if count % BATCH_LIMIT == 0:
                await batch.commit()
                batch = self.db.batch()
        if count % BATCH_LIMIT:
            await batch.commit()
        return count

    async def run(self, fn: Callable[[Tx], Awaitable[T]]) -> T:
        @async_transactional
        async def attempt(transaction: AsyncTransaction) -> T:
            return await fn(_FirestoreTx(self.db, transaction))

        result: T = await attempt(self.db.transaction())
        return result
