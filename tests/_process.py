"""Run checks in an isolated Python environment."""

import os
import subprocess
import sys
from collections.abc import Mapping


def run_python(*, source: str, environment: Mapping[str, str | None]) -> None:
    """Set or remove environment entries in a child process."""
    variables = {
        name: value
        for name, value in os.environ.items()
        if name not in environment
    }
    variables.update(
        {
            name: value
            for name, value in environment.items()
            if value is not None
        }
    )
    _ = subprocess.run(  # noqa: S603 - fixed test command
        args=[sys.executable, "-c", source],
        env=variables,
        check=True,
    )
