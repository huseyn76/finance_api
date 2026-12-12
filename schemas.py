"""Pydantic models: the shape of data crossing the HTTP boundary."""

from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# WHY Literal: restricts a value to a fixed set. Pydantic rejects anything else
# with a 422, and the allowed values are listed in the /docs page.
ReadingStatus = Literal["to-read", "reading", "finished"]


# WHY a base class: fields shared by input and output are declared only once.
class BookBase(BaseModel):
    # WHY Field constraints: bad data is rejected before your code runs,
    # so the endpoint body never needs manual "if len(title) == 0" checks.
    title: str = Field(min_length=1, max_length=200)
    author: str = Field(min_length=1, max_length=100)
    pages: int = Field(gt=0, le=10_000)
    # WHY datetime.date: "2024-13-40" is rejected and you get a real date object.
    published_date: date
    status: ReadingStatus = "to-read"


class BookCreate(BookBase):
    """What the client is allowed to SEND."""

    # str_strip_whitespace: "   " becomes "" and then fails min_length=1.
    # extra="forbid": unknown keys (a typo, or a client-chosen "id") give a 422
    # instead of being silently ignored.
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")


# WHY separate from BookCreate: input and output are different contracts.
# The server owns `id`, so clients must not send it but must receive it. Using
# this as response_model also filters out any column not declared here, so a
# future internal column (e.g. owner_secret) cannot leak by accident.
class BookResponse(BookBase):
    """What the server PROMISES to return."""

    id: int
