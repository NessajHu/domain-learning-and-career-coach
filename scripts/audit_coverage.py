from __future__ import annotations

import argparse
from pathlib import Path

from common import emit, find_table

REQUIRED_COLUMNS = {
    "job_requirement_id",
    "工作任务",
    "capability_id",
    "node_id",
    "材料 ID",
    "独立检查",
    "迁移任务",
    "真实任务门禁",
    "沟通或协作检查",
    "状态",
}


def main() -> int:
    parser = argparse.ArgumentParser(description="审计岗位要求到知识、材料和考核的覆盖情况")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    audit_path = workspace / "coverage-audit.md"
    if not audit_path.exists():
        emit({"ok": False, "errors": ["缺少 coverage-audit.md"]}, args.json)
        return 1

    table = find_table(audit_path.read_text(encoding="utf-8"), REQUIRED_COLUMNS)
    if not table:
        emit({"ok": False, "errors": ["coverage-audit.md 没有完整的覆盖矩阵"]}, args.json)
        return 1

    headers, rows = table
    index = {name: headers.index(name) for name in headers}
    gaps: list[dict[str, object]] = []
    covered = 0
    for row in rows:
        requirement = row[index["job_requirement_id"]].strip()
        if not requirement:
            continue
        missing = [column for column in REQUIRED_COLUMNS - {"job_requirement_id", "状态"} if not row[index[column]].strip()]
        status = row[index["状态"]].strip()
        if status not in {"已覆盖", "通过", "covered"}:
            missing.append("状态=" + (status or "空值"))
        if missing:
            gaps.append({"job_requirement_id": requirement, "missing": sorted(missing)})
        else:
            covered += 1

    total = covered + len(gaps)
    ratio = round(covered / total, 3) if total else 0
    payload = {
        "ok": not gaps and total > 0,
        "workspace": str(workspace),
        "total_requirements": total,
        "covered": covered,
        "coverage_ratio": ratio,
        "gaps": gaps,
        "errors": [] if not gaps and total > 0 else ["存在未覆盖岗位要求或覆盖矩阵为空"],
    }
    emit(payload, args.json)
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

