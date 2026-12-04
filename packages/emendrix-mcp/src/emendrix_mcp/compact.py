"""A tool's answer as one compact JSON text beside the same object as structured content.

Left to itself the SDK writes the text copy of a result with an indent of two, which a client
that reads the text pays for in characters and the structured copy never needed. Wrapping the
function to hand back a finished `CallToolResult` keeps the structured content and the output
schema exactly as the SDK would build them (the schema is read off the wrapped signature, which
`functools.wraps` exposes) and makes the text the same object with no whitespace.
"""

from __future__ import annotations

import functools
import inspect
from collections.abc import Awaitable, Callable
from typing import cast, overload

from mcp.types import CallToolResult, TextContent
from pydantic import BaseModel

__all__ = ["answer", "compact"]


def answer(result: BaseModel) -> CallToolResult:
    """`result` as a tool answer: compact JSON text and the structured object, dumped alike."""
    return CallToolResult(
        content=[TextContent(type="text", text=result.model_dump_json(by_alias=True))],
        structured_content=result.model_dump(mode="json", by_alias=True),
    )


@overload
def compact[**P, R: BaseModel](
    fn: Callable[P, Awaitable[R]],
) -> Callable[P, Awaitable[CallToolResult]]: ...


@overload
def compact[**P, R: BaseModel](fn: Callable[P, R]) -> Callable[P, CallToolResult]: ...


def compact[**P](
    fn: Callable[P, BaseModel] | Callable[P, Awaitable[BaseModel]],
) -> Callable[P, CallToolResult] | Callable[P, Awaitable[CallToolResult]]:
    """Answer `fn`'s result as a `CallToolResult` whose text is the compact JSON of it.

    Exceptions pass through untouched, so the SDK still reports a failing tool as an error.
    """
    if inspect.iscoroutinefunction(fn):
        coroutine = cast("Callable[P, Awaitable[BaseModel]]", fn)

        @functools.wraps(fn)
        async def answer_async(*args: P.args, **kwargs: P.kwargs) -> CallToolResult:
            return answer(await coroutine(*args, **kwargs))

        return answer_async

    plain = cast("Callable[P, BaseModel]", fn)

    @functools.wraps(fn)
    def answer_sync(*args: P.args, **kwargs: P.kwargs) -> CallToolResult:
        return answer(plain(*args, **kwargs))

    return answer_sync
