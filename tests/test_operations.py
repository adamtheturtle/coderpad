"""Every pinned operation must have both sync and async methods."""

import inspect
from pathlib import Path

import pytest
from pydantic import BaseModel

from coderpad import AsyncCoderPad, CoderPad


class _Spec(BaseModel):
    """HTTP method names keyed by relative path."""

    paths: dict[str, dict[str, object]]


# pyrefly: ignore[partially-unknown-type]  # https://github.com/pyrefly-org/pyrefly/issues/5715
@pytest.mark.asyncio
async def test_operation_coverage() -> None:
    """Match the checked-in public method inventory to both specifications."""
    root = Path(__file__).parent
    expected = {
        f"{method.upper()} {path}"
        for filename in ("openapi.json", "screen.openapi.json")
        for path, operations in _Spec.model_validate_json(
            json_data=(root.parent / "spec" / filename).read_text(
                encoding="utf-8"
            )
        ).paths.items()
        for method in operations
        if method != "parameters"
    }
    with CoderPad(api_key="test", screen_api_key="other") as sync:
        async with AsyncCoderPad(
            api_key="test", screen_api_key="other"
        ) as asynchronous:
            for line in (
                (root / "operations.txt")
                .read_text(encoding="utf-8")
                .splitlines()
            ):
                operation, name = line.rsplit(sep=" ", maxsplit=1)
                expected.remove(operation)

                assert callable(_resolve(client=sync, name=name))
                assert inspect.iscoroutinefunction(
                    obj=_resolve(client=asynchronous, name=name)
                )
    assert len(expected) == 0


def _resolve(*, client: object, name: str) -> object:
    """Resolve a dotted public method name."""
    for part in name.split(sep="."):
        client = object.__getattribute__(client, part)
    return client
