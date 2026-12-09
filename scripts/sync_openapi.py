#!/usr/bin/env python3
"""Format the CoderPad OpenAPI document for shared review."""

from __future__ import annotations

import sys

from coderpad._openapi_sync import run_sync

if __name__ == "__main__":
    raise SystemExit(run_sync(arguments=sys.argv[1:]))
