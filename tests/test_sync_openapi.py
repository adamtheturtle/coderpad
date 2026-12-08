"""Tests for the OpenAPI sync maintainer helpers."""

from __future__ import annotations

import json
from pathlib import Path
from typing import TYPE_CHECKING

import pytest

from coderpad._openapi_sync import SyncArguments, run_sync
from tests.openapi_mock import parse_json_mapping

if TYPE_CHECKING:
    from coderpad.json_types import JsonValue


def test_main_writes_normalized_spec(*, tmp_path: Path) -> None:
    """The sync entry point formats the published paths unchanged."""
    source = tmp_path / "export.json"
    target = tmp_path / "openapi.json"
    document: dict[str, JsonValue] = {
        "openapi": "3.0.3",
        "servers": [{"url": "https://app.coderpad.io/api"}],
        "paths": {
            "/pads": {"get": {}},
            "/pads/{id}": {"put": {"operationId": "updatePad"}},
        },
    }
    _ = source.write_text(data=json.dumps(obj=document), encoding="utf-8")

    exit_code = run_sync(
        arguments=[str(object=source), "--target", str(object=target)],
    )

    assert exit_code == 0
    written = parse_json_mapping(text=target.read_text(encoding="utf-8"))
    assert written == document


def test_main_rejects_non_object_root(*, tmp_path: Path) -> None:
    """A non-object OpenAPI root fails fast."""
    source = Path(tmp_path, "export.json")
    _ = source.write_text(data="[]", encoding="utf-8")
    with pytest.raises(expected_exception=SystemExit):
        _ = run_sync(
            arguments=[
                str(object=source),
                "--target",
                str(object=tmp_path / "out"),
            ],
        )


def test_main_requires_explicit_target(*, tmp_path: Path) -> None:
    """A refresh cannot silently replace the consumer's contract."""
    with pytest.raises(expected_exception=SystemExit) as exception:
        _ = run_sync(arguments=[str(object=tmp_path / "export.json")])
    expected_exit_code = 2
    assert exception.value.code == expected_exit_code


def test_main_requires_source(*, tmp_path: Path) -> None:
    """A missing input path is rejected before the namespace is used."""
    with pytest.raises(expected_exception=SystemExit) as exception:
        _ = run_sync(arguments=["--target", str(object=tmp_path / "out")])
    expected_exit_code = 2
    assert exception.value.code == expected_exit_code


@pytest.mark.parametrize(
    argnames=("source", "target"),
    argvalues=[
        (None, None),
        (Path("source.json"), None),
        (None, Path("target.json")),
    ],
)
def test_incomplete_arguments_have_no_paths(
    *,
    source: Path | None,
    target: Path | None,
) -> None:
    """An incomplete namespace cannot supply paths to the sync
    operation.
    """
    arguments = SyncArguments()
    arguments.source = source
    arguments.target = target

    with pytest.raises(
        expected_exception=ValueError,
        match="source and target paths are required",
    ):
        _ = arguments.paths()
