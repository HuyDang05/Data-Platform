"""Normalize measured security and reliability evidence for the human report."""

import csv
import json
import statistics
from collections.abc import Callable
from pathlib import Path

from tests.reporting.catalog import write_csv


def prepare(output: Path, results: list[dict]) -> None:
    # Keep all repetitions; the aggregate uses the median of the three measured runs.
    path = output / "metrics/read_concurrency.csv"
    if path.exists():
        with path.open(encoding="utf-8-sig", newline="") as stream:
            samples = list(csv.DictReader(stream))
        grouped = {}
        for row in samples:
            if row.get("concurrency"):
                grouped.setdefault(row["concurrency"], []).append(row)
        summaries = []
        for concurrency, repetitions in sorted(grouped.items(), key=lambda item: int(item[0])):
            fields = ("throughput_per_second", "p50", "p95", "p99", "error_rate")
            summaries.append(
                dict(
                    concurrency=int(concurrency),
                    repetitions=len(repetitions),
                    aggregate="median",
                    **{
                        key: statistics.median(float(row[key]) for row in repetitions)
                        for key in fields
                    },
                    total_requests=sum(int(row["sample_count"]) for row in repetitions),
                    total_errors=sum(
                        round(float(row["error_rate"]) * int(row["sample_count"]))
                        for row in repetitions
                    ),
                )
            )
        write_csv(output / "metrics/read_concurrency_summary.csv", summaries)
    vulnerability_rows = []
    path = output / "metrics/pip-audit.json"
    if path.exists():
        try:
            payload = json.loads(path.read_text(encoding="utf-8"))
        except ValueError:
            payload = {}
        for package in payload.get("dependencies", []):
            for vulnerability in package.get("vulns", []):
                vulnerability_rows.append(
                    dict(
                        ecosystem="Python",
                        package=package["name"],
                        version=package.get("version"),
                        severity="NOT_PROVIDED",
                        advisory=vulnerability["id"],
                        fix_versions=";".join(vulnerability.get("fix_versions", [])),
                    )
                )
    path = output / "logs/npm-audit.log"
    if path.exists():
        raw = path.read_text(encoding="utf-8", errors="replace")
        index = raw.find("{")
        if index >= 0:
            try:
                payload, _ = json.JSONDecoder().raw_decode(raw[index:])
            except ValueError:
                payload = {}
            for name, issue in payload.get("vulnerabilities", {}).items():
                vulnerability_rows.append(
                    dict(
                        ecosystem="npm-production",
                        package=name,
                        version=issue.get("range"),
                        severity=issue["severity"],
                        advisory=issue.get("name"),
                        fix_versions=str(issue.get("fixAvailable")),
                    )
                )
    write_csv(
        output / "metrics/dependency_vulnerabilities.csv",
        vulnerability_rows,
        ["ecosystem", "package", "version", "severity", "advisory", "fix_versions"],
    )
    measurements = {}
    for path in (output / "metrics").glob("*recovery.csv"):
        with path.open(encoding="utf-8-sig", newline="") as source:
            for row in csv.DictReader(source):
                if row.get("tc"):
                    measurements[row["tc"]] = row
    reliability = []
    for row in results:
        for tc in row.get("tc", []):
            if tc.startswith("TC-REL-"):
                reliability.append(
                    dict(
                        tc=tc,
                        status=row["status"],
                        recovery_seconds=measurements.get(tc, {}).get("recovery_seconds"),
                        lost_tasks=measurements.get(tc, {}).get("lost_tasks"),
                        duplicates=measurements.get(tc, {}).get("duplicates"),
                        scope=measurements.get(tc, {}).get("scope", row["nodeid"]),
                    )
                )
    write_csv(
        output / "metrics/reliability.csv",
        reliability,
        ["tc", "status", "recovery_seconds", "lost_tasks", "duplicates", "scope"],
    )
    slow = [
        dict(nodeid=r["nodeid"], duration_seconds=r["duration"], reference_seconds=2)
        for r in results
        if r["lane"] == "L1" and r["level"] in {"unit", "contract"} and r["duration"] > 2
    ]
    write_csv(
        output / "metrics/l1_duration_deviations.csv",
        slow,
        ["nodeid", "duration_seconds", "reference_seconds"],
    )


def metric_sections(output: Path, table: Callable[[list[str], list[list]], str]) -> str:
    sections = []
    for title, filename, fields in [
        (
            "Hiệu năng endpoint",
            "endpoint_latency.csv",
            ["endpoint", "repetition", "p50", "p95", "p99"],
        ),
        (
            "Tải đồng thời",
            "read_concurrency.csv",
            ["concurrency", "repetition", "throughput_per_second", "p95", "error_rate"],
        ),
        (
            "Chịu lỗi",
            "reliability.csv",
            ["tc", "status", "recovery_seconds", "lost_tasks", "duplicates"],
        ),
        (
            "Audit dependency",
            "dependency_vulnerabilities.csv",
            ["ecosystem", "package", "severity", "advisory", "fix_versions"],
        ),
        (
            "Chất lượng truy xuất",
            "retrieval_abc.csv",
            ["mode", "metric", "value", "ci95_low", "ci95_high"],
        ),
        *MEASURED_TABLES,
    ]:
        path = output / "metrics" / filename
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
            if rows and "status" in rows[0] and "reason" in rows[0]:
                content = table(["Trạng thái", "Lý do"], [[r["status"], r["reason"]] for r in rows])
            elif rows:
                content = table(fields, [[r.get(field, "") for field in fields] for r in rows])
            else:
                content = (
                    "Không có bản ghi trong lượt này; "
                    "xem log để phân biệt chưa chạy và không phát hiện."
                )
        else:
            content = "BLOCKED: chưa có số đo trong lượt này."
        sections.append("### " + title + "\n\n" + content)
    for title, filename in MEASURED_FACTS:
        path = output / "metrics" / filename
        if path.exists():
            facts = json.loads(path.read_text(encoding="utf-8"))
            content = table(
                ["Chỉ số", "Giá trị"],
                [
                    [key, json.dumps(value, ensure_ascii=False)[:300]]
                    for key, value in facts.items()
                ],
            )
        else:
            content = "BLOCKED: chưa có số đo trong lượt này."
        sections.append("### " + title + "\n\n" + content)
    return "\n\n".join(sections)


#: Measured CSV evidence written by system, reliability and performance tests.
MEASURED_TABLES = [
    (
        "Điểm bão hòa tải đọc (TC-PERF-002, trung vị 3 lần)",
        "read_saturation.csv",
        [
            "concurrency",
            "throughput_per_second",
            "p95_ms",
            "error_rate",
            "throughput_gain",
            "saturation_point",
        ],
    ),
    ("Lỗi dưới tải (TC-PERF-002)", "load_errors.csv", ["key", "count"]),
    (
        "Thông lượng Tầng 2 theo bước, DS-01 bản ghi (TC-PERF-004; thời gian do worker đo)",
        "layer2_throughput.csv",
        ["module", "task", "tasks", "median_seconds", "p95_seconds", "records_per_worker_second"],
    ),
    (
        "Thông lượng Tầng 2 theo bước, DS-02 tài liệu (TC-PERF-004)",
        "layer2_document_throughput.csv",
        ["module", "task", "tasks", "median_seconds", "p95_seconds", "documents_per_minute"],
    ),
    (
        "Thời gian task Tầng 3 theo module (TC-PERF-007)",
        "layer3_module_tasks.csv",
        ["module", "task", "tasks", "median_seconds", "p95_seconds", "total_seconds"],
    ),
    ("Độ trễ hàng đợi (TC-PERF-006)", "queue_latency.csv", ["scenario", "p50", "p95", "p99"]),
    (
        "Vật chất hóa Tầng 3 (TC-PERF-007)",
        "layer3_materialization.csv",
        [
            "manifest_version",
            "state",
            "planned_entries",
            "job_seconds",
            "publish_to_completed_seconds",
        ],
    ),
    (
        "HNSW so với tìm kiếm chính xác (TC-QUAL-004)",
        "hnsw.csv",
        ["ef_search", "recall_at_10", "p95"],
    ),
    (
        "Bảo toàn dữ liệu tại M04 (TC-QUAL-005)",
        "conservation.csv",
        [
            "collection",
            "source_records",
            "m04_outputs",
            "accepted",
            "rejected_with_reason",
            "unexplained",
        ],
    ),
    (
        "Phát hiện lỗi cố ý DS-01 (TC-QUAL-006)",
        "fault_detection.csv",
        ["collection", "record", "fault", "field", "detected", "reasons"],
    ),
    (
        "Phục hồi tiến trình (TC-REL-001, TC-REL-008)",
        "process_recovery.csv",
        ["tc", "interrupted_module", "attempt_before", "attempt_after", "recovery_seconds"],
    ),
]
#: Measured JSON facts (key/value) written by system and reliability tests.
MEASURED_FACTS = [
    ("Tổng hợp phát hiện lỗi cố ý (TC-QUAL-006)", "fault_detection_summary.json"),
    ("Phát hành v2 sau duyệt và truy vấn ghim (TC-SYS-004)", "release_v2.json"),
    ("Tái lập nội dung (TC-SYS-006)", "reproducibility.json"),
    ("Mất thông điệp kích hoạt Tầng 3 (TC-REL-006)", "layer3_lost_kick.json"),
    ("Neo4j ngừng khi vật chất hóa (TC-REL-007)", "layer3_neo4j_outage.json"),
    ("Đồng bộ lại đồ thị sau mất dữ liệu (TC-L3-010)", "graph_resync.json"),
    ("Ràng buộc nội dung Tầng 3 với bản kê (TC-L3-011)", "layer3_content_bindings.json"),
    ("Truy xuất biến hình (TC-QUAL-007)", "metamorphic_retrieval.json"),
]
