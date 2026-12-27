from __future__ import annotations

import argparse
from pathlib import Path

from common import emit, find_table, key_values, read_text


GATES = ["基础", "工作任务", "交付", "人机协作", "迁移", "沟通"]
PASSED = {"通过", "passed"}


def main() -> int:
    parser = argparse.ArgumentParser(description="汇总能力门禁、简历事实和岗位记录的求职就绪状态")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    errors: list[str] = []
    blockers: list[str] = []
    warnings: list[str] = []

    capability_path = workspace / "capability-map.md"
    if not capability_path.is_file():
        errors.append("缺少 capability-map.md")
        emit({"ok": False, "ready_for_applications": False, "errors": errors, "blockers": blockers, "warnings": warnings}, args.json)
        return 1
    gate_table = find_table(read_text(capability_path), {"gate", "通过条件", "当前证据", "评审者", "不确定性", "状态"})
    gate_status: dict[str, str] = {}
    if not gate_table:
        errors.append("capability-map.md 缺少门禁证据表")
    else:
        headers, rows = gate_table
        index = {name: headers.index(name) for name in headers}
        for row in rows:
            gate = row[index["gate"]].strip()
            if not gate:
                continue
            status = row[index["状态"]].strip()
            gate_status[gate] = status
            if status in PASSED:
                for field in ("当前证据", "评审者", "不确定性"):
                    if not row[index[field]].strip():
                        errors.append(f"门禁 {gate} 已通过但缺少{field}")
            elif gate in GATES:
                blockers.append(f"门禁 {gate} 当前状态为 {status or '空'}")
    for gate in GATES:
        if gate not in gate_status:
            blockers.append(f"缺少门禁 {gate}")

    resume_status = "none"
    progress_path = workspace / "progress.md"
    if progress_path.is_file():
        resume_status = key_values(read_text(progress_path)).get("resume_status", "none")
    if resume_status != "verified":
        blockers.append(f"resume_status={resume_status}，需要 verified 简历事实")

    job_path = workspace / "job-search.md"
    active_jobs = 0
    if job_path.is_file():
        jobs = find_table(read_text(job_path), {"job_id", "来源", "发布或抓取日期", "状态"})
        if jobs:
            headers, rows = jobs
            index = {name: headers.index(name) for name in headers}
            for row in rows:
                if row[index["job_id"]].strip() and row[index["来源"]].strip() and row[index["发布或抓取日期"]].strip():
                    if row[index["状态"]].strip() not in {"已关闭", "closed", "拒绝"}:
                        active_jobs += 1
    if active_jobs == 0:
        blockers.append("没有带来源和日期的开放岗位记录")

    ready = not errors and not blockers
    payload = {
        "ok": not errors,
        "ready_for_applications": ready,
        "gate_status": gate_status,
        "resume_status": resume_status,
        "active_jobs": active_jobs,
        "errors": errors,
        "blockers": blockers,
        "warnings": warnings,
    }
    emit(payload, args.json)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())
