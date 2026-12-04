"""Rebuild the local Compose API from a temporary Docker context outside OneDrive."""

from pathlib import Path
from shutil import copyfile, copytree, ignore_patterns
from subprocess import CalledProcessError, run
from tempfile import TemporaryDirectory


def main() -> None:
    repo = Path(__file__).resolve().parents[2]
    with TemporaryDirectory(prefix="niveshaksh-docker-") as directory:
        context = Path(directory)
        (context / "backend").mkdir()
        for filename in (".dockerignore", "backend/Dockerfile", "backend/alembic.ini", "backend/requirements.txt"):
            copyfile(repo / filename, context / filename)
        for folder in ("backend/app", "backend/scripts", "db/migrations"):
            copytree(
                repo / folder,
                context / folder,
                symlinks=True,
                copy_function=copyfile,
                ignore=ignore_patterns("__pycache__", "*.pyc", ".env*"),
            )
        run(
            ["docker", "build", "-t", "niveshaksh-staging-api:local", "-f", "backend/Dockerfile", "."],
            cwd=context,
            check=True,
        )

    run(
        ["docker", "compose", "--env-file", ".env.staging", "up", "-d", "--no-build", "--wait", "api"],
        cwd=repo,
        check=True,
    )


if __name__ == "__main__":
    try:
        main()
    except CalledProcessError as error:
        raise SystemExit(error.returncode) from None
