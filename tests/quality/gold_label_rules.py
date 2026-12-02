"""Documented labelling rules for DS-03 (entity pairs), applied to the sampler worksheet.

Rules are fixed before labelling and cite only evidence visible in the worksheet (identifiers,
contact data, mention keys), never the M05 outcome shown for context. A pair without enough
evidence is marked ``uncertain`` and excluded from the gold file; nothing is forced to a label.

CUSTOMER   same official customer id and no contact conflict          -> match
           different official id, different phone and (email absent or different) -> non-match
           anything else (shared phone/email with different id, ...)  -> uncertain
ORDER      official order id equal -> match, different -> non-match (an order number is unique)
TICKET     official ticket id equal -> match, different -> non-match
MENTION    same mention key (phone / order / ticket number) -> match, different key -> non-match

``left_cluster_id`` / ``right_cluster_id`` are the real-world entity the evidence points to
(official id or mention key). Limitation to state in the thesis: for these synthetic sources the
official identifier *is* the ground truth of identity, so labels agree with M05's deterministic
rule by construction on identifier-equal pairs; the measurement is mostly informative on
identifier-different pairs (false merges) and on candidate recall.

    uv run python tests/quality/gold_label_rules.py [--reviewer NAME]
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

WORK = Path(__file__).resolve().parents[2] / "tests/data/work/ds03-entity-pairs.csv"
REVIEWER = "claude-labeler (AI, delegated by project owner; second-person review pending)"


def label(row: dict) -> dict:
    left, right = json.loads(row["left_values"]), json.loads(row["right_values"])
    kind = row["entity_type"]
    if kind == "DOCUMENT_MENTION":
        a, b = left.get("MENTION_KEY"), right.get("MENTION_KEY")
        if not a or not b:
            return dict(uncertain="1", evidence="Thiếu khóa nhắc tới")
        return _decide(a == b, "mention:" + a, "mention:" + b, f"Khóa nhắc tới {a} và {b}")
    a, b = left.get("TRUSTED_IDENTIFIER"), right.get("TRUSTED_IDENTIFIER")
    if not a or not b:
        return dict(uncertain="1", evidence="Thiếu mã định danh chính thức")
    prefix = {"CUSTOMER": "customer", "ORDER": "order", "TICKET_COMPLAINT": "ticket"}[kind]
    same_id = a == b
    if kind == "CUSTOMER":
        phone = left.get("PHONE") == right.get("PHONE")
        email_a, email_b = (left.get("EMAIL") or "").lower(), (right.get("EMAIL") or "").lower()
        email = bool(email_a) and email_a == email_b
        if same_id and (phone or not (left.get("PHONE") and right.get("PHONE"))):
            return _decide(
                True, f"{prefix}:{a}", f"{prefix}:{b}", f"Cùng mã khách {a}, cùng số điện thoại"
            )
        if not same_id and not phone and not email:
            same_name = left.get("NAME") == right.get("NAME")
            note = "; chỉ trùng tên" if same_name else ""
            return _decide(
                False, f"{prefix}:{a}", f"{prefix}:{b}",
                f"Khác mã khách ({a} / {b}), khác số điện thoại và email{note}",
            )  # fmt: skip
        return dict(uncertain="1", evidence=f"Mã {a}/{b} nhưng liên hệ mâu thuẫn hoặc trùng")
    return _decide(same_id, f"{prefix}:{a}", f"{prefix}:{b}", f"Mã định danh {a} và {b}")


def _decide(match: bool, left_cluster: str, right_cluster: str, evidence: str) -> dict:
    return dict(
        match="true" if match else "false",
        left_cluster_id=left_cluster,
        right_cluster_id=right_cluster,
        evidence=evidence,
        uncertain="",
    )


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reviewer", default=REVIEWER)
    args = parser.parse_args()
    with WORK.open(encoding="utf-8-sig", newline="") as stream:
        reader = csv.DictReader(stream)
        fields = reader.fieldnames or []
        rows = list(reader)
    for row in rows:
        row.update(label(row), reviewer=args.reviewer)
    with WORK.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)
    labelled = [r for r in rows if not r["uncertain"]]
    print(
        f"{len(labelled)} labelled ({sum(r['match'] == 'true' for r in labelled)} match, "
        f"{sum(r['match'] == 'false' for r in labelled)} non-match), "
        f"{len(rows) - len(labelled)} uncertain"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
