from __future__ import annotations

import argparse
from pathlib import Path

from common import emit, find_table, read_text


def main() -> int:
    parser = argparse.ArgumentParser(description="检查 JD 和求职漏斗记录是否具备可审计字段")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    path = workspace / "job-search.md"
    if not path.is_file():
        emit({"ok": False, "errors": ["缺少 job-search.md"], "warnings": []}, args.json)
        return 1

    text = read_text(path)
    errors: list[str] = []
    warnings: list[str] = []

    jobs = find_table(text, {"job_id", "岗位", "来源", "发布或抓取日期", "状态"})
    if not jobs:
        errors.append("job-search.md 缺少目标岗位表")
    else:
        headers, rows = jobs
        index = {name: headers.index(name) for name in headers}
        active = 0
        for row_number, row in enumerate(rows, start=1):
            job_id = row[index["job_id"]].strip()
            if not job_id:
                continue
            active += 1
            for field in ("来源", "发布或抓取日期", "状态"):
                if not row[index[field]].strip():
                    errors.append(f"岗位 {job_id} 第 {row_number} 行缺少{field}")
        if active == 0:
            warnings.append("还没有记录岗位，不能开始逐岗匹配")

    mapping = find_table(text, {"job_id", "JD 要求原文", "来源类型", "能力 ID", "我的证据 ID"})
    if not mapping:
        errors.append("job-search.md 缺少 JD 能力映射表")
    else:
        headers, rows = mapping
        index = {name: headers.index(name) for name in headers}
        for row_number, row in enumerate(rows, start=1):
            meaningful = [cell.strip() for cell in row if cell.strip() and cell.strip() not in {"官方 JD", "第一手"}]
            if not meaningful:
                continue
            if not row[index["job_id"]].strip():
                errors.append(f"JD 映射第 {row_number} 行缺少 job_id")
            if not row[index["来源类型"]].strip():
                errors.append(f"JD 映射第 {row_number} 行缺少来源类型")
            if not row[index["能力 ID"]].strip():
                warnings.append(f"JD 映射第 {row_number} 行尚未关联能力 ID")
            if not row[index["我的证据 ID"]].strip():
                warnings.append(f"JD 映射第 {row_number} 行尚未关联证据 ID")

    interviews = find_table(text, {"source_id", "公司", "岗位和职级", "来源层级", "日期", "可信度"})
    if interviews:
        headers, rows = interviews
        index = {name: headers.index(name) for name in headers}
        for row_number, row in enumerate(rows, start=1):
            meaningful = [cell.strip() for cell in row if cell.strip() and cell.strip() not in {"官方 JD", "第一手"}]
            if not meaningful:
                continue
            source_id = row[index["source_id"]].strip() or f"row-{row_number}"
            for field in ("来源层级", "日期", "可信度"):
                if not row[index[field]].strip():
                    warnings.append(f"面经来源 {source_id} 缺少{field}")

    applications = find_table(text, {"application_id", "job_id", "简历版本", "日期", "当前阶段"})
    if applications:
        headers, rows = applications
        index = {name: headers.index(name) for name in headers}
        for row_number, row in enumerate(rows, start=1):
            if not any(cell.strip() for cell in row):
                continue
            application_id = row[index["application_id"]].strip() or f"row-{row_number}"
            for field in ("job_id", "简历版本", "日期", "当前阶段"):
                if not row[index[field]].strip():
                    warnings.append(f"投递 {application_id} 缺少{field}")

    payload = {"ok": not errors, "workspace": str(workspace), "errors": errors, "warnings": warnings}
    emit(payload, args.json)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
