# ruff: noqa: E501, S603, S607
# Long Vietnamese report paragraphs are intentional; subprocess argv are fixed version-control/tool queries.
"""Reproducible reports; missing execution evidence never counts as a pass."""

import importlib.metadata
import json
import os
import platform
import re
import subprocess
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from tests.reporting.catalog import ROOT, catalogue, write_csv


def environment() -> dict:
    versions = {}
    for name in (
        "fastapi",
        "celery",
        "sqlalchemy",
        "sentence-transformers",
        "pytest",
        "hypothesis",
        "pytest-xdist",
        "psutil",
    ):
        try:
            versions[name] = importlib.metadata.version(name)
        except importlib.metadata.PackageNotFoundError:
            versions[name] = "NOT_INSTALLED"
    for name in ("uv", "node"):
        try:
            versions[name] = subprocess.check_output(
                [name, "--version"], text=True, timeout=10
            ).strip()
        except (OSError, subprocess.SubprocessError):
            versions[name] = "NOT_AVAILABLE"
    try:
        import psutil

        ram = psutil.virtual_memory().total
    except ImportError:
        ram = None
    return dict(
        timestamp=datetime.now(ZoneInfo("Asia/Ho_Chi_Minh")).isoformat(),
        os=platform.platform(),
        cpu=platform.processor(),
        cpu_count=os.cpu_count(),
        ram_bytes=ram,
        python=sys.version,
        versions=versions,
        seed=int(os.getenv("DP_TEST_SEED", "20261201")),
        commit=subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        dirty=bool(
            subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip()
        ),
        gold_manifest=json.loads((ROOT / "tests/data/MANIFEST.json").read_text(encoding="utf-8")),
    )


def parse_junit(path: Path, lane: str, *, trusted: bool = True) -> list[dict]:
    import defusedxml.ElementTree as ET

    rows = []
    if not path.exists():
        return rows
    for case in ET.parse(path).iter("testcase"):
        failure = case.find("failure")
        if failure is None:
            failure = case.find("error")
        skipped = case.find("skipped")
        name = case.get("name", "")
        status = "FAIL" if failure is not None else "SKIPPED" if skipped is not None else "PASS"
        rows.append(
            dict(
                nodeid=case.get("classname", "") + "::" + name,
                tc=re.findall(r"TC-[A-Z0-9]+-\d{3}", name)
                or ["TC-UI-005" if "accessibility" in str(path) else "TC-UI-001"],
                requirements=re.findall(r"(?:NFR|FR)-\d{2}", name) or ["FR-15"],
                lane=lane,
                level="frontend",
                status=status,
                duration=float(case.get("time", 0)),
                message=failure.text or failure.get("message", "") if failure is not None else "",
            )
        )
    if not trusted:
        for row in rows:
            if row["status"] == "PASS":
                row["status"] = "BLOCKED"
                row["message"] = (
                    "Vitest process reported an unhandled error or incomplete execution; "
                    "JUnit PASS cannot be trusted. See the command log."
                )
    return rows


def latex_escape(text: object) -> str:
    if isinstance(text, float) or re.fullmatch(r"-?\d+\.\d+", str(text)):
        return str(text).replace(".", "{,}")
    replacements = {
        "\\": r"\textbackslash{}",
        "&": r"\&",
        "%": r"\%",
        "$": r"\$",
        "#": r"\#",
        "_": r"\_",
        "{": r"\{",
        "}": r"\}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
    }
    return "".join(replacements.get(c, c) for c in str(text))


def table(headers: list[str], rows: list[list]) -> str:
    return "\n".join(
        ["| " + " | ".join(headers) + " |", "| " + " | ".join("---" for _ in headers) + " |"]
        + [
            "| " + " | ".join(str(c).replace("|", "/").replace("\n", " ") for c in row) + " |"
            for row in rows
        ]
    )


def render(output: Path, rows: list[dict], env: dict, inventory: list[dict]) -> int:
    from tests.reporting.measurements import metric_sections, prepare

    catalog = catalogue()
    from tests.support.roles import matrix

    role_rows = matrix()
    write_csv(output / "metrics/role_matrix.csv", role_rows)
    covered = {tc for row in rows for tc in row.get("tc", [])}
    for tc, spec in catalog.items():
        if tc in covered:
            continue
        optional = tc in {"TC-UI-003", "TC-UI-004"}
        lane = (
            "L3"
            if spec["suite"] == "QUAL"
            else "L2"
            if spec["suite"] in {"SYS", "REL", "PERF"}
            else "L1"
        )
        reason = (
            "Ngoài phạm vi: Playwright tùy chọn chưa được yêu cầu."
            if optional
            else "Chưa có bằng chứng chạy đủ điều kiện này; xem inventory.csv và implementation_gaps.csv."
        )
        rows.append(
            dict(
                nodeid=tc,
                tc=[tc],
                requirements=spec["requirements"],
                lane=lane,
                level="plan-condition",
                status="SKIPPED" if optional else "BLOCKED",
                duration=0,
                message=reason,
            )
        )
    prepare(output, rows)
    counts = Counter(row["status"] for row in rows)
    defects = []
    defect_ids = {}
    for row in rows:
        if row["status"] == "FAIL":
            if (
                row["level"] == "command"
                and row["nodeid"].endswith(("backend", "frontend", "accessibility"))
                and any(
                    item["lane"] == row["lane"]
                    and item["level"] not in {"command", "plan-condition"}
                    and item["status"] == "FAIL"
                    and (
                        (row["nodeid"].endswith("backend") and item["level"] != "frontend")
                        or (
                            row["nodeid"].endswith("frontend")
                            and item["level"] == "frontend"
                            and "TC-UI-005" not in item.get("tc", [])
                        )
                        or (
                            row["nodeid"].endswith("accessibility")
                            and item["level"] == "frontend"
                            and "TC-UI-005" in item.get("tc", [])
                        )
                    )
                    for item in rows
                )
            ):
                continue
            if row["nodeid"] in defect_ids:
                row["defect"] = defect_ids[row["nodeid"]]
                continue
            defect_id = f"DEF-{len(defects) + 1:03}"
            row["defect"] = defect_id
            defect_ids[row["nodeid"]] = defect_id
            defects.append(
                dict(
                    id=defect_id,
                    tc=";".join(row.get("tc", [])),
                    summary=row["nodeid"],
                    reproduce=row.get("command")
                    or (
                        "uv run python tests/run_all.py --lanes "
                        + row["lane"]
                        + " --match "
                        + row["nodeid"].split("::")[-1].split("[")[0]
                    ),
                    expected="Các assertion và cổng kiểm thử đạt.",
                    actual=row.get("message", "")[:4000],
                    severity=(
                        "Thấp"
                        if any(name in row["nodeid"] for name in ("openapi", "composition_roots"))
                        else "Cần rà soát"
                        if row["nodeid"] in {"bandit", "pip-audit", "npm-audit", "detect-secrets"}
                        else "Trung bình (tạm phân loại)"
                    ),
                    module=row.get("level"),
                    state="OPEN",
                    fix_commit="",
                )
            )
    defects.append(
        dict(
            id=f"DEF-{len(defects) + 1:03}",
            tc="TC-L2-024",
            summary="Kế hoạch ghi 18 luật M08; mã hiện tại có QR-001..QR-016",
            reproduce="Đối chiếu domain/quality_rules.py với TEST_PLAN.md",
            expected="Tài liệu khớp danh mục luật trong mã",
            actual="16 luật",
            severity="Thấp",
            module="L2-M08",
            state="OPEN",
            fix_commit="",
        )
    )
    write_csv(output / "defects.csv", defects)
    write_csv(output / "inventory.csv", inventory)
    gaps, conditions = [], []
    mapped = {tc for item in inventory for tc in item.get("tc", "").split(";") if tc}
    for tc in catalog:
        evidence = [r for r in rows if tc in r.get("tc", []) and r["level"] != "plan-condition"]
        status = (
            "PARTIAL_EXECUTION_EVIDENCE"
            if evidence
            else "IMPLEMENTED_NOT_EXECUTED"
            if tc in mapped
            else "NO_AUTOMATED_CASE_LINKED"
        )
        reason = (
            "Ch\u1ec9 x\u00e1c nh\u1eadn c\u00e1c assertion \u0111\u00e3 ch\u1ea1y; c\u1ea7n r\u00e0 so\u00e1t m\u1ee9c ph\u1ee7 to\u00e0n b\u1ed9 \u0111i\u1ec1u ki\u1ec7n."
            if evidence
            else "C\u00f3 test \u0111\u01b0\u1ee3c g\u1eafn m\u00e3 nh\u01b0ng ch\u01b0a c\u00f3 b\u1eb1ng ch\u1ee9ng h\u1ee3p l\u1ec7 trong b\u00e1o c\u00e1o."
            if tc in mapped
            else "Ch\u01b0a c\u00f3 ca t\u1ef1 \u0111\u1ed9ng \u0111\u01b0\u1ee3c g\u1eafn m\u00e3; c\u1ea7n tri\u1ec3n khai ho\u1eb7c r\u00e0 so\u00e1t \u00e1nh x\u1ea1."
        )
        item = dict(tc=tc, status=status, reason=reason)
        if not evidence:
            gaps.append(item)
        conditions.append(
            dict(
                **item,
                observed_outcomes=";".join(sorted({r["status"] for r in evidence})),
                unique_tests=len({r["nodeid"] for r in evidence}),
                executions=len(evidence),
            )
        )
    write_csv(output / "implementation_gaps.csv", gaps, ["tc", "status", "reason"])
    write_csv(output / "metrics/condition_status.csv", conditions)
    write_csv(
        output / "metrics/results.csv",
        [
            dict(
                nodeid=r["nodeid"],
                lane=r["lane"],
                level=r["level"],
                status=r["status"],
                duration_seconds=r["duration"],
                tc=";".join(r.get("tc", [])),
            )
            for r in rows
        ],
    )
    (output / "results.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    (output / "environment.json").write_text(
        json.dumps(env, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    req_rows = []
    for req in [f"FR-{i:02}" for i in range(1, 16)] + [f"NFR-{i:02}" for i in range(1, 8)]:
        group = [r for r in rows if req in r.get("requirements", [])]
        passed = sum(r["status"] == "PASS" for r in group)
        executed = sum(r["status"] in {"PASS", "FAIL", "XFAIL"} for r in group)
        req_rows.append(
            [
                req,
                len(group),
                executed,
                passed,
                "; ".join(sorted({tc for r in group for tc in r.get("tc", [])})),
                "Đạt một phần" if passed else "Chưa đạt",
            ]
        )
    write_csv(
        output / "metrics/requirements.csv",
        [
            dict(
                zip(
                    ["requirement", "total", "executed", "passed", "cases", "conclusion"],
                    r,
                    strict=True,
                )
            )
            for r in req_rows
        ],
    )
    by_suite = {}
    for row in rows:
        keys = {tc.split("-")[1] for tc in row.get("tc", [])} or {"LEGACY"}
        for key in keys:
            by_suite.setdefault(key, Counter())[row["status"]] += 1
    statuses = ["PASS", "FAIL", "BLOCKED", "SKIPPED", "XFAIL"]
    suite_rows = [[key] + [c[s] for s in statuses] for key, c in sorted(by_suite.items())]
    level_rows = [
        [key] + [sum(r["level"] == key and r["status"] == s for r in rows) for s in statuses]
        for key in sorted({r["level"] for r in rows})
    ]
    lane_rows = [
        [key] + [sum(r["lane"] == key and r["status"] == s for r in rows) for s in statuses]
        for key in sorted({r["lane"] for r in rows})
    ]
    coverage_rows = []
    import defusedxml.ElementTree as ET

    for path in sorted((output / "coverage").glob("*/coverage.xml")):
        tree = ET.parse(path)
        for package in tree.iter("package"):
            coverage_rows.append(
                [
                    path.parent.name,
                    package.get("name"),
                    package.get("line-rate"),
                    package.get("branch-rate"),
                ]
            )
    conclusion = (
        "CHƯA ĐẠT tiêu chí kết thúc"
        if counts["FAIL"] or counts["BLOCKED"]
        else "Cần đánh giá cổng độ phủ và 3 lần chạy ổn định trước nghiệm thu"
    )
    sections = [
        (
            "Thông tin chung",
            f"Báo cáo KHKT-DP-01. Commit: {env['commit']}. Thời điểm: {env['timestamp']}. Cây mã có thay đổi: {env['dirty']}.",
        ),
        (
            "Tóm tắt",
            f"{conclusion}. Tổng kết: "
            + ", ".join(f"{k}: {v}" for k, v in sorted(counts.items()))
            + ".",
        ),
        (
            "Môi trường kiểm thử",
            table(
                ["Thuộc tính", "Giá trị"], [[k, v] for k, v in env.items() if k != "gold_manifest"]
            ),
        ),
        (
            "Sai khác so với kế hoạch",
            "M08 có 16 luật thay vì 18. DS-03 mở rộng, DS-04 và DS-05 chưa được chủ dự án gán nhãn. Không chạy hay đặt lại dữ liệu thật. Các điều kiện thiếu bằng chứng được ghi BLOCKED; ánh xạ file không chứng minh mọi nhánh của điều kiện đã được phủ.",
        ),
        (
            "Tổng hợp kết quả",
            table(["Bộ", *statuses], suite_rows)
            + "\n\n"
            + table(["Mức", *statuses], level_rows)
            + "\n\n"
            + table(["Làn", *statuses], lane_rows)
            + "\n\n"
            + table(["Làn", "Gói", "Phủ dòng", "Phủ nhánh"], coverage_rows),
        ),
        (
            "Ma trận truy vết yêu cầu",
            table(["Yêu cầu", "Tổng", "Đã chạy", "Đạt", "Mã ca", "Kết luận"], req_rows),
        ),
        (
            "Kết quả phi chức năng",
            "Số liệu đo được nằm trong metrics/. Không suy diễn số liệu hiệu năng hoặc chất lượng khi thiếu dữ liệu. R@k được định nghĩa là success@k. Khoảng tin cậy dùng Wilson hoặc bootstrap 10 000 lần với seed cố định.",
        ),
        (
            "Lỗi",
            table(
                ["Mã", "Ca", "Tóm tắt", "Mức", "Trạng thái"],
                [[d["id"], d["tc"], d["summary"], d["severity"], d["state"]] for d in defects],
            ),
        ),
        (
            "Đánh giá",
            "Xem kết quả theo yêu cầu và mức kiểm thử. Các ca PASS chỉ xác nhận assertion thực sự đã chạy, không đại diện toàn bộ điều kiện trong kế hoạch.",
        ),
        (
            "Hạn chế",
            "Môi trường Windows một máy; Neo4j Community thay AuraDB; PostgreSQL cục bộ thay Supabase. Dữ liệu tổng hợp chỉ dùng kiểm thử chức năng. Các tuyến chưa hiện thực, OIDC, OCR, tải sản xuất và E2E trình duyệt nằm ngoài phạm vi.",
        ),
        (
            "Kết luận và khuyến nghị",
            conclusion + ". Hoàn thành các mục BLOCKED và phân loại lỗi trước khi nghiệm thu.",
        ),
        (
            "Phụ lục",
            "Danh sách đầy đủ: results.json; kết quả thô: junit/; lệnh và log: logs/; khoảng trống: implementation_gaps.csv.",
        ),
    ]
    sections[1] = (
        sections[1][0],
        sections[1][1]
        + "\n\n"
        + "S\u1ed1 \u0111\u1ebfm bao g\u1ed3m c\u00e1c l\u1ea7n th\u1ef1c thi test, l\u1ec7nh ki\u1ec3m tra v\u00e0 \u0111i\u1ec1u ki\u1ec7n k\u1ebf ho\u1ea1ch ch\u01b0a c\u00f3 b\u1eb1ng ch\u1ee9ng. L1 l\u1eb7p ba l\u1ea7n \u0111\u01b0\u1ee3c gi\u1eef ri\u00eang; \u0111\u00e2y kh\u00f4ng ph\u1ea3i s\u1ed1 ca duy nh\u1ea5t. Xem b\u1ea3ng theo m\u1ee9c \u0111\u1ec3 ph\u00e2n bi\u1ec7t.",
    )
    if env.get("evidence_parts"):
        sections[0] = (
            sections[0][0],
            sections[0][1]
            + "\n\n"
            + "B\u00e1o c\u00e1o t\u1ed5ng h\u1ee3p c\u00e1c l\u01b0\u1ee3t ch\u1ea1y c\u00f9ng commit v\u00e0 seed. Chi ti\u1ebft ch\u1ecdn b\u1eb1ng ch\u1ee9ng v\u00e0 checksum: provenance.json. "
            + env.get("merge_note", ""),
        )
    sections[6] = (sections[6][0], sections[6][1] + "\n\n" + metric_sections(output, table))
    markdown = "# BÁO CÁO HOÀN THÀNH KIỂM THỬ\n\n" + "\n\n".join(
        f"## {i}. {title}\n\n{body}" for i, (title, body) in enumerate(sections, 1)
    )
    (output / "TEST_REPORT.md").write_text(markdown, encoding="utf-8")
    from tests.reporting.exports import extra_exports, html_report

    (output / "TEST_REPORT.html").write_text(html_report(markdown), encoding="utf-8")
    latex_dir = output / "latex"
    latex_dir.mkdir(exist_ok=True)
    for name, headers, data in [
        ("summary", ["Bộ", *statuses], suite_rows),
        ("levels", ["Mức", *statuses], level_rows),
        ("coverage", ["Làn", "Gói", "Dòng", "Nhánh"], coverage_rows),
        ("traceability", ["Yêu cầu", "Tổng", "Chạy", "Đạt", "Ca", "Kết luận"], req_rows),
        (
            "defects",
            ["Mã", "Tóm tắt", "Mức"],
            [[d["id"], d["summary"], d["severity"]] for d in defects],
        ),
    ]:
        cols = (
            "|"
            + "|".join(
                r">{\raggedright\arraybackslash}p{" + str(round(13 / len(headers), 2)) + "cm}"
                for _ in headers
            )
            + "|"
        )
        head = " & ".join(map(latex_escape, headers)) + r" \\ \hline"
        content = (
            r"\begin{longtable}{"
            + cols
            + "}\n"
            + r"\caption{"
            + latex_escape(name)
            + "}"
            + r"\label{tab:c4-"
            + name
            + r"}\\\hline"
            + "\n"
            + head
            + "\n"
            + r"\endfirsthead"
            + "\n"
            + r"\multicolumn{"
            + str(len(headers))
            + r"}{l}{Bảng \thetable\ (tiếp theo)}\\"
            + "\n"
            + head
            + "\n"
            + r"\endhead"
            + "\n"
        )
        content += "\n".join(" & ".join(map(latex_escape, r)) + r" \\" for r in data)
        (latex_dir / (name + ".tex")).write_text(
            content + "\n" + r"\end{longtable}" + "\n", encoding="utf-8"
        )
    extra_exports(output, latex_escape)
    # Vector PDF generated only from actual counts. Missing performance data gets no fabricated plot.
    try:
        import matplotlib

        matplotlib.use("Agg")
        import matplotlib.pyplot as plt

        (output / "figures").mkdir(exist_ok=True)
        fig, ax = plt.subplots(figsize=(7, 4))
        ax.bar(list(counts), list(counts.values()), color="white", edgecolor="black", hatch="//")
        ax.set(xlabel="Trạng thái", ylabel="Số ca kiểm thử")
        fig.tight_layout()
        fig.savefig(output / "figures/results.pdf")
        plt.close(fig)
    except ImportError:
        pass
    return 1 if counts["FAIL"] else 2 if counts["BLOCKED"] else 0
