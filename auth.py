"""Authentication as a reusable FastAPI dependency."""

import os
import secrets

from fastapi import HTTPException, Security, status
from fastapi.security import APIKeyHeader

# WHY APIKeyHeader: it reads the X-Token header AND adds an "Authorize" button
# to /docs. auto_error=False lets us choose the 401 response ourselves.
token_header = APIKeyHeader(name="X-Token", auto_error=False)


# WHY a dependency: the check is written once and attached to routes
# declaratively, instead of being repeated inside every endpoint.
async def require_token(token: str | None = Security(token_header)) -> None:
    # Read at request time, so tests can change the variable without reimporting.
    # The default is for learning only: a real app should refuse to start
    # without a configured secret.
    expected = os.getenv("API_TOKEN", "secret-token-123")

    # WHY compare_digest: `==` can stop at the first differing character, which
    # leaks timing information. Comparing bytes also copes with non-ASCII input.
    if token is None or not secrets.compare_digest(token.encode(), expected.encode()):
        # WHY raise: it stops the request here; the endpoint never runs.
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or missing X-Token header",
            headers={"WWW-Authenticate": "APIKey"},
        )
