"""List or remove test-owned Docker projects after an interrupted test run.

No project is removed without --project. Ownership is checked against Compose labels.
"""

import argparse
import json
import os
import re
import secrets
import shutil
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
COMPOSE = ROOT / "tests/infra/compose.test.yml"
DOCKER = shutil.which("docker")


def docker(*args: str) -> str:
    if DOCKER is None:
        raise RuntimeError("Docker CLI is unavailable")
    result = subprocess.run(  # noqa: S603 - fixed docker argv, no shell
        [DOCKER, *args],
        capture_output=True,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=True,
        timeout=60,
    )
    return result.stdout


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--project", help="Remove exactly one verified dp-test-<12 hex> project")
    args = parser.parse_args()
    identifiers = docker("ps", "-aq", "--filter", "label=com.docker.compose.project").split()
    projects = set()
    for identifier in identifiers:
        labels = (
            json.loads(docker("inspect", "--format", "{{json .Config.Labels}}", identifier)) or {}
        )
        project = labels.get("com.docker.compose.project", "")
        config_files = labels.get("com.docker.compose.project.config_files", "").split(",")
        if re.fullmatch(r"dp-test-[0-9a-f]{12}", project) and any(
            Path(path).resolve() == COMPOSE.resolve() for path in config_files
        ):
            projects.add(project)
    if args.project is None:
        print("\n".join(sorted(projects)) or "No test-owned projects found.")
        return
    if args.project not in projects:
        raise ValueError("Project ownership was not verified; refusing cleanup")
    env = dict(os.environ)
    env["DP_TEST_PASSWORD"] = secrets.token_urlsafe(24)
    env.update({f"DP_TEST_{name}_PORT": "1" for name in ("POSTGRES", "REDIS", "MONGODB", "NEO4J")})
    subprocess.run(  # noqa: S603 - exact project verified above
        [
            DOCKER,
            "compose",
            "--env-file",
            str(COMPOSE.with_suffix(".env")),
            "-p",
            args.project,
            "-f",
            str(COMPOSE),
            "down",
            "--volumes",
            "--remove-orphans",
        ],
        cwd=ROOT,
        env=env,
        check=True,
        timeout=120,
    )


if __name__ == "__main__":
    main()
