"""Persistence layer: the only module that contains SQL.

WHY isolate SQL here: routers deal with HTTP, this file deals with storage.
Nothing below knows about status codes or requests.
"""

import os
from collections.abc import AsyncIterator
from typing import Any

import aiosqlite

from schemas import BookCreate

# WHY an env var: tests or deployments can use another file without code edits.
DB_PATH = os.getenv("BOOK_DB_PATH", "books.db")

# WHY IF NOT EXISTS: safe to run on every startup.
# WHY CHECK constraints when Pydantic already validates: the database still
# protects itself from scripts or future code that skip the API.
# AUTOINCREMENT: the id of a deleted book is never handed out again.
CREATE_TABLE_SQL = """
CREATE TABLE IF NOT EXISTS books (
    id             INTEGER PRIMARY KEY AUTOINCREMENT,
    title          TEXT    NOT NULL,
    author         TEXT    NOT NULL,
    pages          INTEGER NOT NULL CHECK (pages > 0),
    published_date TEXT    NOT NULL,  -- SQLite has no DATE type; ISO 8601 text
    status         TEXT    NOT NULL CHECK (status IN ('to-read', 'reading', 'finished'))
)
"""


async def init_db() -> None:
    """Create the schema. Called once from the app's lifespan."""
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(CREATE_TABLE_SQL)
        await db.commit()


async def get_db() -> AsyncIterator[aiosqlite.Connection]:
    """FastAPI dependency: one connection per request.

    WHY yield: code before it is setup, code after it is teardown. Leaving the
    `async with` closes the connection, even if the endpoint raised.
    WHY per request: concurrent requests never share a transaction.
    """
    async with aiosqlite.connect(DB_PATH) as db:
        # Rows behave like mappings (row["title"]) instead of bare tuples.
        db.row_factory = aiosqlite.Row
        yield db


# ---------------------------------------------------------------------------
# CRUD helpers
#
# WHY `?` placeholders prevent SQL injection: the SQL text and the values are
# handed to SQLite separately. The statement is parsed first and the values are
# bound afterwards, so a title like "x'); DROP TABLE books;--" is stored as
# plain text and can never become SQL. NEVER build queries with f-strings or +.
# ---------------------------------------------------------------------------


async def create_book(db: aiosqlite.Connection, book: BookCreate) -> dict[str, Any]:
    cursor = await db.execute(
        "INSERT INTO books (title, author, pages, published_date, status) "
        "VALUES (?, ?, ?, ?, ?)",
        (
            book.title,
            book.author,
            book.pages,
            # Explicit conversion: sqlite3's implicit date adapter is deprecated.
            book.published_date.isoformat(),
            book.status,
        ),
    )
    # WHY commit: without it the insert is rolled back when the connection closes.
    await db.commit()
    # lastrowid is the id SQLite just generated.
    return {"id": cursor.lastrowid, **book.model_dump()}


async def list_books(db: aiosqlite.Connection) -> list[dict[str, Any]]:
    # ORDER BY: SQL guarantees no row order without it.
    # A real API would also paginate with "LIMIT ? OFFSET ?".
    async with db.execute("SELECT * FROM books ORDER BY id") as cursor:
        rows = await cursor.fetchall()
    return [dict(row) for row in rows]


async def get_book(db: aiosqlite.Connection, book_id: int) -> dict[str, Any] | None:
    # (book_id,) has a trailing comma because parameters must be a sequence.
    async with db.execute("SELECT * FROM books WHERE id = ?", (book_id,)) as cursor:
        row = await cursor.fetchone()
    # WHY return None: "not found" is a fact here; the router turns it into 404.
    return dict(row) if row else None


async def delete_book(db: aiosqlite.Connection, book_id: int) -> bool:
    cursor = await db.execute("DELETE FROM books WHERE id = ?", (book_id,))
    await db.commit()
    # rowcount tells us if anything matched, without a separate SELECT first.
    return cursor.rowcount > 0
