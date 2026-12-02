"""Export only measured data; absent measurements are explicitly BLOCKED."""

import csv
import html
from collections.abc import Callable
from pathlib import Path

TABLES = {
    "role-permissions": (
        "role_matrix.csv",
        ["method", "endpoint", "role", "expected_allowed", "actual_allowed"],
    ),
    "reliability": (
        "reliability.csv",
        ["tc", "status", "recovery_seconds", "lost_tasks", "duplicates"],
    ),
    "endpoint-performance": (
        "endpoint_latency.csv",
        ["endpoint", "repetition", "p50", "p95", "p99"],
    ),
    "read-load": (
        "read_concurrency.csv",
        ["concurrency", "repetition", "throughput_per_second", "p95", "error_rate"],
    ),
    "entity-quality": (
        "entity_quality.csv",
        ["partition", "precision", "recall", "f1", "ci95_low", "ci95_high"],
    ),
    "retrieval-quality": (
        "retrieval_abc.csv",
        ["mode", "metric", "value", "ci95_low", "ci95_high"],
    ),
    "hnsw": ("hnsw.csv", ["ef_search", "recall_at_10", "p95"]),
    "read-saturation": (
        "read_saturation.csv",
        ["concurrency", "throughput_per_second", "p95_ms", "error_rate", "saturation_point"],
    ),
    "layer2-throughput": (
        "layer2_throughput.csv",
        ["module", "tasks", "median_seconds", "p95_seconds", "records_per_worker_second"],
    ),
    "layer2-document-throughput": (
        "layer2_document_throughput.csv",
        ["module", "tasks", "median_seconds", "p95_seconds", "documents_per_minute"],
    ),
    "layer3-module-tasks": (
        "layer3_module_tasks.csv",
        ["module", "task", "tasks", "median_seconds", "p95_seconds"],
    ),
    "queue-latency": ("queue_latency.csv", ["scenario", "p50", "p95", "p99"]),
    "layer3-materialization": (
        "layer3_materialization.csv",
        [
            "manifest_version",
            "state",
            "planned_entries",
            "job_seconds",
            "publish_to_completed_seconds",
        ],
    ),
    "conservation": (
        "conservation.csv",
        ["collection", "source_records", "m04_outputs", "rejected_with_reason", "unexplained"],
    ),
    "fault-detection": ("fault_detection.csv", ["collection", "fault", "field", "detected"]),
    "process-recovery": (
        "process_recovery.csv",
        ["tc", "interrupted_module", "attempt_after", "recovery_seconds"],
    ),
}


def extra_exports(output: Path, escape: Callable[[object], str]) -> None:
    (output / "figures").mkdir(exist_ok=True)
    for name, (filename, fields) in TABLES.items():
        path = output / "metrics" / filename
        if path.exists():
            with path.open(encoding="utf-8-sig", newline="") as source:
                rows = list(csv.DictReader(source))
        else:
            rows = [{"status": "BLOCKED", "reason": "Chưa có số đo hoặc chưa chạy đủ điều kiện"}]
            from tests.reporting.catalog import write_csv

            write_csv(path, rows)
        if rows and "status" in rows[0] and "reason" in rows[0]:
            fields = ["status", "reason"]
        columns = "|".join(
            r">{\raggedright\arraybackslash}p{" + str(round(13 / len(fields), 2)) + "cm}"
            for _ in fields
        )
        header = " & ".join(escape(f) for f in fields) + r" \\ \hline"
        content = (
            r"\begin{longtable}{"
            + columns
            + "}\n"
            + r"\caption{"
            + escape(name)
            + "}"
            + r"\label{tab:c4-"
            + name
            + r"}\\\hline"
            + "\n"
        )
        content += (
            header
            + "\n"
            + r"\endfirsthead"
            + "\n"
            + r"\multicolumn{"
            + str(len(fields))
            + r"}{l}{Bảng \thetable\ (tiếp theo)}\\"
            + "\n"
            + header
            + "\n"
            + r"\endhead"
            + "\n"
        )
        content += "\n".join(
            " & ".join(escape(row.get(f, "")) for f in fields) + r" \\" for row in rows
        )
        (output / "latex" / (name + ".tex")).write_text(
            content + "\n" + r"\end{longtable}" + "\n", encoding="utf-8"
        )
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        path = output / "metrics/read_concurrency.csv"
        with path.open(encoding="utf-8-sig", newline="") as source:
            rows = [r for r in csv.DictReader(source) if r.get("concurrency")]
        if rows:
            import statistics

            levels = sorted({int(r["concurrency"]) for r in rows})
            for field, name, ylabel in [
                ("p95", "latency-by-concurrency", "Độ trễ p95 (ms)"),
                ("throughput_per_second", "throughput-by-concurrency", "Thông lượng (yêu cầu/s)"),
            ]:
                values = [
                    statistics.median(float(r[field]) for r in rows if int(r["concurrency"]) == c)
                    for c in levels
                ]
                fig, ax = plt.subplots()
                ax.plot(levels, values, "k--o")
                ax.set(xlabel="Số yêu cầu đồng thời", ylabel=ylabel)
                fig.tight_layout()
                fig.savefig(output / "figures" / (name + ".pdf"))
                plt.close(fig)
    except ImportError:
        pass


def html_report(markdown: str) -> str:
    try:
        from markdown_it import MarkdownIt

        body = MarkdownIt("commonmark", {"html": False}).enable("table").render(markdown)
    except ImportError:
        body = "<pre>" + html.escape(markdown) + "</pre>"
    return (
        '<!doctype html><html lang="vi"><meta charset="utf-8"><title>Báo cáo kiểm thử</title>'
        "<style>body{max-width:1280px;margin:32px auto;padding:16px;font:15px/1.6 system-ui}"
        "table{border-collapse:collapse;width:100%;display:block;overflow:auto}th,td{border:1px solid #bbb;"
        "padding:7px;text-align:left;vertical-align:top}th{background:#eee}"
        "pre{white-space:pre-wrap;overflow-wrap:anywhere}a{color:#174ea6}</style>"
        + body
        + "</html>"
    )
