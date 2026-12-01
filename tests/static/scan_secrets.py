"""Scan only the explicit safe tracked-file list, without emitting candidate values."""

import json
import sys
from pathlib import Path

from detect_secrets import SecretsCollection
from detect_secrets.settings import default_settings

paths = json.loads(Path(sys.argv[1]).read_text(encoding="utf-8"))
with default_settings():
    secrets = SecretsCollection()
    for path in paths:
        secrets.scan_file(path)
rows = [
    {"file": file, "line": secret.line_number, "type": secret.type}
    for file, findings in secrets.data.items()
    for secret in findings
]
Path(sys.argv[2]).write_text(json.dumps(rows, indent=2), encoding="utf-8")
print(f"Unreviewed secret candidates: {len(rows)} (values omitted)")
raise SystemExit(1 if rows else 0)
