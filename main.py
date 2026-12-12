"""Application entry point: wires together startup, middleware and routers."""

import logging
import time
from collections.abc import AsyncIterator, Awaitable, Callable
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request, Response

import database
from routers import books

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logger = logging.getLogger("book_api")


# WHY lifespan: code before `yield` runs once at startup, before any request is
# accepted; code after `yield` runs once at shutdown. It replaces the deprecated
# @app.on_event("startup") / ("shutdown") hooks.
@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    await database.init_db()
    logger.info("Database ready at %s", database.DB_PATH)
    yield
    # Nothing to clean up: connections are opened and closed per request.


app = FastAPI(title="Book Tracker", lifespan=lifespan)


# WHY middleware: it wraps EVERY request (including 401s and 404s), so logging
# lives in one place instead of in each endpoint.
@app.middleware("http")
async def log_requests(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    # WHY perf_counter: a monotonic, high-resolution clock. time.time() can jump
    # if the system clock is adjusted.
    start = time.perf_counter()
    status_code = 500  # what the client gets if something below raises
    try:
        # Everything before this line happens on the way in; call_next runs
        # routing, dependencies and the endpoint; then we continue on the way out.
        response = await call_next(request)
        status_code = response.status_code
        return response
    finally:
        # `finally` logs even when the request crashed. The duration covers the
        # time until the response is ready to send, not the network transfer.
        duration_ms = (time.perf_counter() - start) * 1000
        logger.info(
            "%s %s -> %d (%.2f ms)",
            request.method, request.url.path, status_code, duration_ms,
        )


app.include_router(books.router)
