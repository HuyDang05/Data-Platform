# ruff: noqa: S311
# Seeded sampling for reproducible labelling worksheets; never used for secrets.
"""Gold-data worksheets: sample candidates from a running stack, then freeze reviewed labels.

The owner labels; this tool never decides a label. It only reads the management API of a
running development stack (no database or environment-file access) and writes worksheets to
``tests/data/work/`` (git-ignored: real values may appear there). ``finalize`` converts a
reviewed worksheet into the gold JSON the quality tests read and prints its SHA-256 for
``tests/data/MANIFEST.json``.

    uv run python tests/quality/gold_candidates.py sample --url http://127.0.0.1:8000
    uv run python tests/quality/gold_candidates.py finalize ds03 --reviewer "..."

DS-03 (entity pairs, >= 200 labelled): stratified by entity type and M05 outcome
(LINKED by M05 / NEAR_MISS rejected by M05 / RANDOM same-type pair), seed 20261201. The partition
(calibration / held_out) is assigned per M05 entity *before* pairing and a pair is kept only when
both sides fall in the same partition, so no entity crosses partitions. The label (match and the
owner's own cluster ids) must come from evidence, not from the M05 outcome shown for context.
DS-05 (retrieval): a draft with every request pinned to the current manifest of each scope and a
chunk catalogue to pick ``relevant_ids`` from; write each question before looking at rankings.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import random
import sys
from collections.abc import Callable, Iterator
from pathlib import Path
from typing import Any

import httpx

ROOT = Path(__file__).resolve().parents[2]
WORK = ROOT / "tests/data/work"
DATA = ROOT / "tests/data"
SEED = 20261201
PREFIX = "/api/management/v1"
DS03_COLUMNS = [
    "pair_id",
    "partition",
    "entity_type",
    "stratum",
    "m05_score",
    "left_id",
    "right_id",
    "left_source",
    "right_source",
    "left_values",
    "right_values",
    "match",
    "left_cluster_id",
    "right_cluster_id",
    "evidence",
    "reviewer",
    "uncertain",
]


def client(url: str, organization: str) -> httpx.Client:
    return httpx.Client(
        base_url=url.rstrip("/") + PREFIX,
        headers={
            "X-Organization-ID": organization,
            "X-Principal-ID": "gold-sampler",
            "X-Roles": "OPERATOR",
        },
        timeout=60,
    )


def pages(http: httpx.Client, path: str, params: dict[str, Any]) -> Iterator[dict]:
    offset: int | None = 0
    while offset is not None:
        response = http.get(path, params={**params, "offset": offset})
        response.raise_for_status()
        body = response.json()
        yield from body.get("items", [])
        offset = body.get("next_offset")


def partition_of(entity_id: str) -> str:
    digest = hashlib.sha256(f"{SEED}:{entity_id}".encode()).digest()
    return "calibration" if digest[0] % 2 == 0 else "held_out"


def compact(member: dict) -> str:
    values = member.get("values") or member.get("mention") or {}
    return json.dumps(values, ensure_ascii=False, sort_keys=True)[:400]


def sample_ds03(http: httpx.Client, target: int, rng: random.Random) -> list[dict]:
    entities = list(pages(http, "/layer2/entity-resolution/explorer/entities", {"limit": 100}))
    details: dict[str, dict] = {}

    def detail(entity_id: str) -> dict:
        if entity_id not in details:
            response = http.get(f"/layer2/entity-resolution/explorer/entities/{entity_id}")
            response.raise_for_status()
            details[entity_id] = response.json()
        return details[entity_id]

    by_type: dict[str, list[dict]] = {}
    for card in entities:
        by_type.setdefault(str(card.get("entity_type")), []).append(card)
    per_type = max(1, target // max(1, len(by_type)))
    rows: list[dict] = []
    seen: set[tuple[str, str]] = set()

    def add(
        kind: str, stratum: str, left: dict, right: dict, eid: tuple[str, str], score: Any
    ) -> None:
        key = tuple(sorted((str(left["member_id"]), str(right["member_id"]))))
        if key in seen or left["member_id"] == right["member_id"]:
            return
        part = {partition_of(eid[0]), partition_of(eid[1])}
        if len(part) != 1:
            return  # would leak an entity across partitions
        seen.add(key)  # type: ignore[arg-type]
        rows.append(
            dict(
                pair_id=f"P{len(rows) + 1:04d}",
                partition=part.pop(),
                entity_type=kind,
                stratum=stratum,
                m05_score="" if score is None else score,
                left_id=left["member_id"],
                right_id=right["member_id"],
                left_source=left.get("source_display_name") or "",
                right_source=right.get("source_display_name") or "",
                left_values=compact(left),
                right_values=compact(right),
            )
        )

    for kind, cards in sorted(by_type.items()):
        rng.shuffle(cards)
        quota = {"LINKED": int(per_type * 0.4), "NEAR_MISS": int(per_type * 0.4)}
        quota["RANDOM"] = per_type - quota["LINKED"] - quota["NEAR_MISS"]
        taken = dict.fromkeys(quota, 0)
        for card in cards:
            if taken["LINKED"] >= quota["LINKED"] and taken["NEAR_MISS"] >= quota["NEAR_MISS"]:
                break
            item = detail(card["entity_id"])
            members = item.get("members", [])
            if taken["LINKED"] < quota["LINKED"] and len(members) >= 2:
                left, right = rng.sample(members, 2)
                before = len(rows)
                add(kind, "LINKED", left, right, (card["entity_id"],) * 2, None)
                taken["LINKED"] += len(rows) - before
            for near in item.get("near_misses", [])[:2]:
                if taken["NEAR_MISS"] >= quota["NEAR_MISS"] or not members:
                    break
                other_id = near.get("other") or (near.get("other_card") or {}).get("entity_id")
                if not other_id:
                    continue
                other = detail(other_id).get("members", [])
                if other:
                    before = len(rows)
                    add(
                        kind,
                        "NEAR_MISS",
                        rng.choice(members),
                        rng.choice(other),
                        (card["entity_id"], other_id),
                        near.get("score_bp") or near.get("score"),
                    )
                    taken["NEAR_MISS"] += len(rows) - before
        attempts = 0
        while taken["RANDOM"] < quota["RANDOM"] and len(cards) >= 2 and attempts < 20 * per_type:
            attempts += 1
            a, b = rng.sample(cards, 2)
            left = detail(a["entity_id"]).get("members", [])
            right = detail(b["entity_id"]).get("members", [])
            if left and right:
                before = len(rows)
                add(
                    kind,
                    "RANDOM",
                    rng.choice(left),
                    rng.choice(right),
                    (a["entity_id"], b["entity_id"]),
                    None,
                )
                taken["RANDOM"] += len(rows) - before
    return rows


def ds05_draft(http: httpx.Client, organization: str) -> tuple[dict, list[dict]]:
    catalogue = http.get("/catalog/manifests").json().get("items", [])
    pins = []
    for scope in catalogue:
        current = scope.get("current") or {}
        if not current.get("manifest_id"):
            continue
        detail = http.get(f"/layer2/quality-review/manifests/{current['manifest_id']}").json()
        pins.append(
            dict(
                scope_key=scope["scope_key"],
                manifest_id=current["manifest_id"],
                manifest_version=current["version"],
                manifest_checksum=detail.get("checksum"),
            )
        )
    chunks = []
    for document in pages(http, "/layer2/chunking-embedding/documents", {"limit": 200}):
        for chunk_set in [document.get("chunk_set_id")] if document.get("chunk_set_id") else []:
            body = http.get(f"/layer2/chunking-embedding/chunk-sets/{chunk_set}").json()
            for chunk in body.get("chunks", body.get("items", [])):
                chunks.append(
                    dict(
                        chunk_id=chunk.get("chunk_id"),
                        document=document.get("display_name") or document.get("asset_id"),
                        ordinal=chunk.get("ordinal"),
                        text=str(chunk.get("text") or chunk.get("preview") or "")[:500],
                    )
                )
    corpus = hashlib.sha256(
        json.dumps(sorted(c["chunk_id"] or "" for c in chunks)).encode()
    ).hexdigest()
    template = json.loads((DATA / "templates/retrieval.example.json").read_text(encoding="utf-8"))
    template.update(
        approved=False,
        snapshot={"organization_id": organization, "pins": pins},
        corpus_checksum=corpus,
        model_profile="FILL: dense profile root shown in Layer 2 > Chunking & embedding",
        queries=[],
    )
    return template, chunks


def write_rows(path: Path, rows: list[dict], columns: list[str]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=columns, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def sample(args: argparse.Namespace, make: Callable[[str, str], httpx.Client] = client) -> int:
    rng = random.Random(SEED)
    with make(args.url, args.organization) as http:
        pairs = sample_ds03(http, args.pairs, rng)
        write_rows(WORK / "ds03-entity-pairs.csv", pairs, DS03_COLUMNS)
        draft, chunks = ds05_draft(http, args.organization)
    (WORK / "ds05-retrieval-draft.json").write_text(
        json.dumps(draft, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    write_rows(
        WORK / "ds05-chunk-catalogue.csv", chunks, ["chunk_id", "document", "ordinal", "text"]
    )
    print(f"DS-03: {len(pairs)} candidate pairs -> {WORK / 'ds03-entity-pairs.csv'}")
    print(f"DS-05: {len(draft['snapshot']['pins'])} pinned scopes, {len(chunks)} chunks")
    return 0


def finalize_ds03(args: argparse.Namespace) -> int:
    with (WORK / "ds03-entity-pairs.csv").open(encoding="utf-8-sig") as stream:
        rows = list(csv.DictReader(stream))
    labelled, skipped = [], 0
    for row in rows:
        if row.get("uncertain", "").strip() or row.get("match", "").strip().lower() not in {
            "true",
            "false",
        }:
            skipped += 1
            continue
        labelled.append(
            dict(
                left_id=row["left_id"],
                right_id=row["right_id"],
                match=row["match"].strip().lower() == "true",
                partition=row["partition"],
                entity_type=row["entity_type"],
                stratum=row["stratum"],
                evidence=row["evidence"].strip(),
                reviewer=row["reviewer"].strip() or args.reviewer,
                left_cluster_id=row["left_cluster_id"].strip(),
                right_cluster_id=row["right_cluster_id"].strip(),
            )
        )
    gold = dict(
        schema_version=1,
        approved=bool(args.approve),
        policy_id=args.policy or "FILL_AFTER_CALIBRATION",
        sampling={"seed": SEED, "strata": ["entity_type", "m05_outcome"], "source": "explorer"},
        pairs=labelled,
    )
    path = DATA / "entity-resolution-gold-v2.json"
    path.write_text(json.dumps(gold, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    print(f"{len(labelled)} labelled pairs ({skipped} unlabelled/uncertain skipped) -> {path}")
    print("sha256:", hashlib.sha256(path.read_bytes()).hexdigest())
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sampler = sub.add_parser("sample")
    sampler.add_argument("--url", default="http://127.0.0.1:8000")
    sampler.add_argument("--organization", default="thesis-org")
    sampler.add_argument("--pairs", type=int, default=260)
    final = sub.add_parser("finalize")
    final.add_argument("dataset", choices=["ds03"])
    final.add_argument("--reviewer", default="")
    final.add_argument("--policy", default="")
    final.add_argument("--approve", action="store_true")
    args = parser.parse_args(argv)
    return sample(args) if args.command == "sample" else finalize_ds03(args)


if __name__ == "__main__":
    sys.exit(main())
