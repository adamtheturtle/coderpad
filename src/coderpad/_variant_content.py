"""JSON request attributes for question variants."""

from collections.abc import Sequence
from inspect import Parameter, signature

from beartype import beartype

from coderpad.json_types import JsonValue
from coderpad.transports import AsyncJSONTransport, JSONTransport
from coderpad.types import (
    Language,
    QuestionVariantFileContent,
    QuestionVariantUnset,
)

UNSET = QuestionVariantUnset.OMITTED


# The client entry points check argument types before calling this helper.
def variant_attributes(
    *,
    language: Language | str | None,
    contents: str | QuestionVariantUnset | None,
    file_contents: Sequence[QuestionVariantFileContent] | str | None,
    solution: str | None,
) -> dict[str, JsonValue]:
    """Encode only supplied attributes, preserving blank code and null
    code.

    Project files layer over the template on create and replace files on
    update. An empty file list restores the template on update.

    raises: ValueError
    post[]:
        ("contents" in _) == (contents is not UNSET)
        "contents" not in _ or _["contents"] == contents
    """
    if contents is not UNSET and file_contents is not None:
        message = "contents and file_contents cannot be combined."
        raise ValueError(message)
    data: dict[str, JsonValue] = {}
    if language is not None:
        data["language"] = (
            language.value if isinstance(language, Language) else language
        )
    if not isinstance(contents, QuestionVariantUnset):
        data["contents"] = contents
    if file_contents is not None:
        data["file_contents"] = (
            file_contents
            if isinstance(file_contents, str)
            else [file.model_dump(exclude_none=True) for file in file_contents]
        )
    if solution is not None:
        data["solution"] = solution
    return data


@beartype
def require_json_transport(*, transport: object) -> JSONTransport:
    """Validate JSON keyword support without confusing callable
    protocols.
    """
    if isinstance(transport, JSONTransport) and _accepts_json(
        transport=transport
    ):
        return transport
    message = "This operation requires a JSON-capable transport."
    raise TypeError(message)


@beartype
def require_async_json_transport(*, transport: object) -> AsyncJSONTransport:
    """Validate JSON support on an asynchronous Interview transport."""
    if isinstance(transport, AsyncJSONTransport) and _accepts_json(
        transport=transport
    ):
        return transport
    message = "This operation requires a JSON-capable transport."
    raise TypeError(message)


@beartype
def _accepts_json(*, transport: JSONTransport | AsyncJSONTransport) -> bool:
    """Return whether the callable accepts the JSON keyword."""
    parameters = signature(obj=transport).parameters
    return "json" in parameters or any(
        parameter.kind == Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )
