"""Run Vulture on Python snippets in the documentation."""

import subprocess
import sys
import tempfile

if __name__ == "__main__":
    with tempfile.TemporaryDirectory(prefix="coderpad-vulture-") as directory:
        # Run the project interpreter and pass document paths as arguments.
        result = subprocess.run(  # noqa: S603
            args=[
                sys.executable,
                "-m",
                "doccmd",
                "--no-write-to-file",
                "--example-workers",
                "0",
                "--language",
                "python",
                "--temporary-root",
                directory,
                # Vulture excludes doccmd_ packages from other hooks.
                "--temporary-file-name-prefix",
                "vulture_docs",
                "--command",
                "vulture",
                *sys.argv[1:],
            ],
            check=False,
        )
    raise SystemExit(result.returncode)
