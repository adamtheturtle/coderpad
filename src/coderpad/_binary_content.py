"""Raw request capability and Screen upload size validation."""

from collections.abc import Mapping
from inspect import Parameter, signature
from typing import Literal

from beartype import beartype

from coderpad.transports import AsyncBinaryTransport, BinaryTransport

type UploadContentType = Literal[
    "application/gzip", "image/png", "image/jpeg", "image/gif"
]

_LIMIT = 52_428_800


@beartype
def validate_screen_upload(*, content: bytes) -> None:
    """Reject oversize files before any upload can start."""
    if len(content) > _LIMIT:
        message = "Screen uploads must not exceed 52428800 bytes."
        raise ValueError(message)


@beartype
def _accepts_content(
    *, transport: BinaryTransport | AsyncBinaryTransport
) -> bool:
    """Check raw-body keyword support on callable transport
    implementations.
    """
    parameters = signature(obj=transport).parameters
    return "content" in parameters or any(
        parameter.kind == Parameter.VAR_KEYWORD
        for parameter in parameters.values()
    )


@beartype
def require_binary_transport(*, transport: object) -> BinaryTransport:
    """Require binary support only when a raw upload is requested."""
    if isinstance(transport, BinaryTransport) and _accepts_content(
        transport=transport
    ):
        return transport
    message = "Screen uploads require a binary-capable transport."
    raise TypeError(message)


@beartype
def require_async_binary_transport(
    *, transport: object
) -> AsyncBinaryTransport:
    """Require asynchronous binary support only for raw uploads."""
    if isinstance(transport, AsyncBinaryTransport) and _accepts_content(
        transport=transport
    ):
        return transport
    message = "Screen uploads require a binary-capable transport."
    raise TypeError(message)


@beartype
def screen_upload_headers(
    *,
    headers: Mapping[str, str],
    content: bytes,
    content_type: UploadContentType,
) -> dict[str, str]:
    """Replace body headers regardless of caller-provided
    capitalization.
    """
    result = {
        name: value
        for name, value in headers.items()
        if name.lower() not in {"content-length", "content-type"}
    }
    result.update(
        {
            "Content-Type": content_type,
            "Content-Length": str(object=len(content)),
        }
    )
    return result
