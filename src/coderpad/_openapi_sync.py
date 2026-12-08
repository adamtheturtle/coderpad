"""Maintainer helpers for preparing shared OpenAPI changes for review."""

from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TypeGuard

from beartype import beartype
from beartype.door import TypeHint

from coderpad.json_types import JsonValue


@dataclass(frozen=True, slots=True, kw_only=True)
class _SyncPaths:
    """Input and output paths for the OpenAPI export."""

    source: Path
    target: Path


class SyncArguments(argparse.Namespace):
    """Parsed command-line arguments."""

    def __init__(self) -> None:
        """Initialize the namespace before parsing required fields."""
        super().__init__()
        self.source: Path | None = None
        self.target: Path | None = None

    def paths(self) -> _SyncPaths:
        """Return both paths once the required arguments are populated.

        Returns:
            The input and output paths.

        Raises:
            ValueError: A required argument has not been populated.
        """
        if self.source is None or self.target is None:
            message = "source and target paths are required"
            raise ValueError(message)
        return _SyncPaths(source=self.source, target=self.target)


@beartype
def _is_object_mapping(value: object, /) -> TypeGuard[dict[str, JsonValue]]:
    """Return whether a JSON value is an object mapping."""
    return TypeHint(hint=dict[str, JsonValue]).is_bearable(obj=value)


@beartype
def run_sync(*, arguments: list[str]) -> int:
    """Run the OpenAPI sync entry point.

    Args:
        arguments: Command-line arguments excluding the program name.

    Returns:
        Process exit code.

    Raises:
        SystemExit: If the arguments are invalid or the OpenAPI
            document root is not a JSON object.
    """
    parser = argparse.ArgumentParser(
        description=(
            "Normalize a CoderPad OpenAPI document "
            "for review in adamtheturtle/coderpad-openapi."
        ),
    )
    _ = parser.add_argument(
        "source",
        type=Path,
        help="Path to a CoderPad OpenAPI JSON file",
    )
    _ = parser.add_argument(
        "--target",
        type=Path,
        required=True,
        help="Output path for the normalized export to review",
    )
    args = parser.parse_args(args=arguments, namespace=SyncArguments())
    paths = args.paths()
    spec: object = json.loads(s=paths.source.read_text(encoding="utf-8"))
    if not _is_object_mapping(spec):
        message = "OpenAPI document root must be a JSON object"
        raise SystemExit(message)
    _ = paths.target.write_text(
        data=json.dumps(obj=spec, indent=2, ensure_ascii=False) + "\n",
        encoding="utf-8",
    )
    _ = sys.stderr.write(
        "Review contract changes in adamtheturtle/coderpad-openapi. "
        "Retain community-maintained contract details.\n",
    )
    _ = sys.stdout.write(f"{paths.target}\n")
    return 0
