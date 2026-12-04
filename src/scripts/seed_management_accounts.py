"""Provision the internal Control Plane accounts (one per role) for ``accounts`` identity mode.

The platform is internal: there is no self-registration. This script writes the access-control
file with one account per role and random passwords, stores only scrypt hashes, and prints the
passwords once. The default role permissions are the gateway's previous role checks.

    .venv\\Scripts\\python.exe src/scripts/seed_management_accounts.py            # dry run
    .venv\\Scripts\\python.exe src/scripts/seed_management_accounts.py --apply    # write the file

An existing file is never replaced without ``--force`` (that also invalidates every session).
Afterwards set ``DATA_PLATFORM_MANAGEMENT_IDENTITY_MODE=accounts`` and restart the API.
"""

from __future__ import annotations

import argparse
import secrets
import string
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "src"))

from data_platform.layer5_management.m01_management_gateway.access.store import (  # noqa: E402
    account_record,
    new_document,
    write_document,
)

ACCOUNTS: tuple[tuple[str, str, str], ...] = (
    ("admin", "Platform Administrator", "PLATFORM_ADMIN"),
    ("operator", "Platform Operator", "OPERATOR"),
    ("steward", "Data Steward", "DATA_STEWARD"),
    ("approver", "Publication Approver", "APPROVER"),
    ("reviewer", "Quality Reviewer", "REVIEWER"),
    ("auditor", "Compliance Auditor", "AUDITOR"),
)


def _password() -> str:
    alphabet = string.ascii_letters + string.digits
    while True:
        body = "".join(secrets.choice(alphabet) for _ in range(12))
        if (
            any(c.islower() for c in body)
            and any(c.isupper() for c in body)
            and any(c.isdigit() for c in body)
        ):
            return f"{body[:4]}-{body[4:8]}-{body[8:]}"


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--file", type=Path, default=ROOT / ".runtime/management/access-control.json"
    )
    parser.add_argument("--organization", default="thesis-org")
    parser.add_argument("--apply", action="store_true", help="write the file (default: dry run)")
    parser.add_argument("--force", action="store_true", help="replace an existing file")
    arguments = parser.parse_args()

    target: Path = arguments.file
    if target.exists() and not arguments.force:
        print(f"{target} already exists; use --force to replace it (all sessions end).")
        return 1
    passwords = {username: _password() for username, _, _ in ACCOUNTS}
    if not arguments.apply:
        print(f"Dry run: would write {len(ACCOUNTS)} accounts to {target}")
        for username, _, role in ACCOUNTS:
            print(f"  {role:<15} {username}")
        return 0
    document = new_document(
        [
            account_record(username, name, role, arguments.organization, passwords[username])
            for username, name, role in ACCOUNTS
        ]
    )
    write_document(target, document)
    print(f"Wrote {target} (organization {arguments.organization}). Passwords (shown once):")
    for username, _, role in ACCOUNTS:
        print(f"  {role:<15} {username:<10} {passwords[username]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
