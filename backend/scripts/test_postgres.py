"""Run the backend suite against a disposable local PostgreSQL container."""

import os
import re
import secrets
import subprocess
import sys
import time
from pathlib import Path

import psycopg


BACKEND = Path(__file__).resolve().parents[1]
DOCKER = ("docker", "--context", "desktop-linux")
IMAGE = "postgres:16-bookworm"


def docker(*args: str, env: dict[str, str] | None = None) -> str:
    result = subprocess.run([*DOCKER, *args], env=env, capture_output=True, text=True, check=False)
    if result.returncode:
        raise RuntimeError(result.stderr.strip() or result.stdout.strip() or "Docker command failed.")
    return result.stdout.strip()


def wait_for_database(dsn: str) -> None:
    deadline = time.monotonic() + 45
    while time.monotonic() < deadline:
        try:
            with psycopg.connect(dsn, connect_timeout=2):
                return
        except psycopg.OperationalError:
            time.sleep(0.5)
    raise RuntimeError("The disposable PostgreSQL container did not accept connections within 45 seconds.")


def main() -> int:
    archive = Path(os.environ.get("NIVESHAKSH_DATASET", BACKEND.parent.parent / "Niveshaksh_dataset_2026-11-27.zip"))
    if not archive.exists():
        raise RuntimeError("The research dataset is missing. Set NIVESHAKSH_DATASET to the local archive path.")

    docker("version", "--format", "{{.Server.Version}}")
    name = f"niveshaksh-dbtest-{secrets.token_hex(8)}"
    password = secrets.token_hex(32)
    docker("run", "--detach", "--rm", "--name", name, "--publish", "127.0.0.1::5432",
           "--env", "POSTGRES_USER=niveshaksh", "--env", "POSTGRES_DB=niveshaksh",
           "--env", "POSTGRES_PASSWORD", IMAGE, env={**os.environ, "POSTGRES_PASSWORD": password})

    try:
        published = docker("port", name, "5432/tcp")
        if (binding := re.fullmatch(r"127\.0\.0\.1:(\d+)", published)) is None:
            raise RuntimeError("Docker did not return a loopback port for the test container.")
        host = f"niveshaksh:{password}@127.0.0.1:{binding[1]}/niveshaksh"
        wait_for_database(f"postgresql://{host}")

        url = f"postgresql+psycopg://{host}"
        environment = {
            **os.environ,
            "APP_ENV": "development",
            "DATABASE_URL": url,
            "TEST_DATABASE_URL": url,
            "NIVESHAKSH_DATASET": str(archive.resolve()),
            "SESSION_SIGNING_KEY": secrets.token_hex(32),
            "LLM_API_KEY": "",
            "LLM_MODEL": "",
            "PYTEST_DISABLE_PLUGIN_AUTOLOAD": "1",
        }
        args = {"cwd": BACKEND, "env": environment, "check": False}
        migration = subprocess.run([sys.executable, "-m", "alembic", "upgrade", "head"], **args)
        if migration.returncode:
            return migration.returncode
        return subprocess.run([sys.executable, "-m", "pytest", "-q", "-rs", "tests"], **args).returncode
    finally:
        docker("stop", name)


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, RuntimeError) as error:
        print(error, file=sys.stderr)
        raise SystemExit(1) from None
