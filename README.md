# Book Tracker (FastAPI + aiosqlite, no ORM)

## Run it

From inside `book_api/`:

```bash
python -m venv .venv
source .venv/bin/activate          # Windows: .venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

Open http://127.0.0.1:8000/docs, click **Authorize**, and enter `secret-token-123`.

```bash
curl -i -X POST http://127.0.0.1:8000/books \
  -H "X-Token: secret-token-123" -H "Content-Type: application/json" \
  -d '{"title":"Dune","author":"Frank Herbert","pages":412,"published_date":"1965-08-01"}'
```

## Walkthrough: one `POST /books`, start to finish

At startup, before any request, `main.lifespan` calls `database.init_db()`, which
creates the table if needed. `main.py` also registers the router from
`routers/books.py`.

| # | File | What happens |
|---|------|--------------|
| 1 | `main.py` | Uvicorn hands the request to the app. `log_requests` starts the timer and calls `call_next`. |
| 2 | `routers/books.py` | FastAPI matches `POST` + `/books` to `create_book`, reads the JSON body, then resolves dependencies. |
| 3 | `auth.py` | `require_token` checks `X-Token`. On failure: 401, and no database connection is opened. |
| 4 | `database.py` | `get_db` opens a connection and `yield`s it. |
| 5 | `schemas.py` | The body is validated into a `BookCreate`; `status` defaults to `"to-read"`. On failure: 422, and the endpoint never runs. |
| 6 | `routers/books.py` | `create_book(book, db)` runs and delegates to `database.create_book`. |
| 7 | `database.py` | Parameterized `INSERT`, `commit`, then returns a dict including the new `id`. SQLite writes to `books.db`. |
| 8 | `schemas.py` | `response_model=BookResponse` validates and filters that dict. The date is serialized as `"1965-08-01"`; status is 201. |
| 9 | `main.py` | `call_next` returns. The `finally` block logs `POST /books -> 201 (… ms)`. |
| 10 | `database.py` | After the response is sent, `get_db` resumes past `yield` and closes the connection. |

```
client -> middleware -> routing -> auth -> get_db -> BookCreate -> endpoint -> INSERT/COMMIT
client <- middleware <------------------------------ BookResponse <-----------------'
```

## Things to try

- Send `"pages": 0` or `"status": "done"` and read the 422 body.
- Send the title `x'); DROP TABLE books;--` and confirm it is stored as plain text.
- Start with `API_TOKEN=abc uvicorn main:app` and see the old token fail.
- Add `PATCH /books/{id}` to change `status`: you will need a new schema, a SQL helper and a route.

## Simplified on purpose

No pagination, migrations or automated tests, one shared token rather than user
accounts, and a default token that a real deployment should not have. A change to
`CREATE TABLE` does not alter an existing `books.db`; delete the file while learning.
