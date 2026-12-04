"""Scan only the explicit safe tracked-file list, without emitting candidate values.

Every candidate is matched against ``secrets-baseline.json``: a reviewed list of
(file, type, hashed_secret) entries, each with the reason it is not a credential. Only
unreviewed candidates fail the gate. Values are never written: detect-secrets already stores
the SHA-1 of the candidate, which is what the baseline compares.

Usage:
    python tests/static/scan_secrets.py FILELIST.json OUTPUT.json
    python tests/static/scan_secrets.py FILELIST.json OUTPUT.json --review
The ``--review`` mode adds unreviewed candidates whose path matches a reviewed category
(``CATEGORIES``) to the baseline and lists the rest; it never accepts an unmatched candidate.
"""

import fnmatch
import json
import sys
from pathlib import Path

from detect_secrets import SecretsCollection
from detect_secrets.settings import default_settings

BASELINE = Path(__file__).with_name("secrets-baseline.json")
#: Reviewed categories: (path pattern, candidate type or "*", reason). First match wins.
CATEGORIES = [
    ("tests/*", "*", "Synthetic test value or canary asserted to be redacted"),
    ("src/frontend/*/*.test.tsx", "*", "Synthetic UI test fixture"),
    (
        "src/frontend/*/sources/wizard/wizard.model.ts",
        "Secret Keyword",
        "UI mask placeholder shown instead of a write-only credential",
    ),
    ("specs/*/examples/*", "*", "Contract example: synthetic checksum, id or redacted DSN"),
    ("docs/design/*", "*", "Design mock-up: synthetic identifier or checksum"),
    (
        "src/*/m07_chunking_embedding/*/sentence_transformer.py",
        "Hex High Entropy String",
        "Pinned public model revision and file checksums",
    ),
    ("README.md", "Hex High Entropy String", "Pinned public model revision"),
    (
        "src/*/m01_processing_workflow/composition.py",
        "Hex High Entropy String",
        "Pinned policy checksum",
    ),
    *(
        (pattern, "Secret Keyword", "Public enum, step, error-code or attribute name, not a value")
        for pattern in (
            "src/*/m01_source_registry/domain/enums.py",
            "src/*/layer1_integration/contracts/v1/problems.py",
            "src/*/m03_validation_discovery/contracts/v1/runs.py",
            "src/*/m03_validation_discovery/domain/validation.py",
            "src/data_platform/bootstrap_layer2.py",
        )
    ),
    (
        "src/*/m01_source_registry/infrastructure/credentials.py",
        "Private Key",
        "PEM header literal used to validate input format",
    ),
]


def candidates(paths: list[str]) -> list[dict]:
    with default_settings():
        secrets = SecretsCollection()
        for path in paths:
            if Path(path).resolve() != BASELINE.resolve():
                secrets.scan_file(path)
    return [
        {
            "file": Path(file).as_posix(),
            "line": secret.line_number,
            "type": secret.type,
            "hashed_secret": secret.secret_hash,
        }
        for file, findings in secrets.data.items()
        for secret in findings
    ]


def key(row: dict) -> tuple[str, str, str]:
    return row["file"], row["type"], row["hashed_secret"]


def category(row: dict) -> str | None:
    for pattern, kind, reason in CATEGORIES:
        if fnmatch.fnmatch(row["file"], pattern) and kind in {"*", row["type"]}:
            return reason
    return None


def main() -> int:
    paths = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
    review = "--review" in sys.argv[3:]
    baseline = json.loads(BASELINE.read_text(encoding="utf-8")) if BASELINE.exists() else []
    reviewed = {key(item): item for item in baseline}
    rows = candidates(paths)
    for row in rows:
        entry = reviewed.get(key(row))
        row["status"] = "REVIEWED" if entry else "NEW"
        row["reason"] = entry["reason"] if entry else ""
    if review:
        for row in rows:
            reason = category(row)
            if row["status"] == "NEW" and reason:
                reviewed[key(row)] = {
                    "file": row["file"],
                    "type": row["type"],
                    "hashed_secret": row["hashed_secret"],
                    "reason": reason,
                }
                row["status"], row["reason"] = "REVIEWED", reason
        BASELINE.write_text(
            json.dumps(sorted(reviewed.values(), key=key), indent=2) + "\n", encoding="utf-8"
        )
    unreviewed = [row for row in rows if row["status"] == "NEW"]
    report = [{k: v for k, v in row.items() if k != "hashed_secret"} for row in rows]
    Path(sys.argv[2]).write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(
        f"Secret candidates: {len(rows)}; reviewed: {len(rows) - len(unreviewed)}; "
        f"unreviewed: {len(unreviewed)} (values omitted)"
    )
    for row in unreviewed:
        print(f"  UNREVIEWED {row['file']}:{row['line']} {row['type']}")
    return 1 if unreviewed else 0


if __name__ == "__main__":
    raise SystemExit(main())
