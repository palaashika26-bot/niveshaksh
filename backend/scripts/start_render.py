"""Migrate the Render database before starting the API."""

import os
import subprocess
import sys


def main() -> None:
    python = sys.executable
    subprocess.run([python, "-m", "alembic", "upgrade", "head"], check=True)
    os.execv(
        python,
        [
            python, "-m", "uvicorn", "app.main:app",
            "--host", "0.0.0.0", "--port", os.environ.get("PORT", "10000"),
            "--no-access-log",
        ],
    )


if __name__ == "__main__":
    main()
