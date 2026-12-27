from __future__ import annotations

import argparse
from pathlib import Path

from common import REQUIRED_FILES, emit, find_table, key_values, meaningful_section


def main() -> int:
    parser = argparse.ArgumentParser(description="检查学习与求职进度文件的一致性")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    errors: list[str] = []
    warnings: list[str] = []

    missing = [name for name in REQUIRED_FILES if not (workspace / name).exists()]
    if missing:
        errors.append("缺少必要文件：" + ", ".join(missing))
        payload = {"ok": False, "workspace": str(workspace), "errors": errors, "warnings": warnings}
        emit(payload, args.json)
        return 1

    progress = (workspace / "progress.md").read_text(encoding="utf-8")
    values = key_values(progress)
    phase = values.get("current_phase", "").strip()
    readiness = values.get("readiness_status", "").strip()
    valid_readiness = {"exploring", "learning", "practicing", "gate_review", "job_ready"}
    if not phase:
        errors.append("progress.md 缺少 current_phase")
    if readiness not in valid_readiness:
        errors.append("readiness_status 无效：" + (readiness or "空值"))
    if not meaningful_section(progress, "当前唯一下一步"):
        errors.append("progress.md 没有可执行的唯一下一步")

    gate_table = find_table(progress, {"门禁", "状态"})
    gates: dict[str, str] = {}
    if gate_table:
        headers, rows = gate_table
        gate_index = headers.index("门禁")
        status_index = headers.index("状态")
        for row in rows:
            if row[gate_index].strip():
                gates[row[gate_index].strip()] = row[status_index].strip()
    else:
        warnings.append("progress.md 没有找到门禁表")

    required_gates = ["基础", "工作任务", "交付", "人机协作", "迁移", "沟通"]
    if readiness == "job_ready":
        not_passed = [gate for gate in required_gates if gates.get(gate) not in {"通过", "passed"}]
        if not_passed:
            errors.append("job_ready 缺少已通过门禁：" + ", ".join(not_passed))

    evidence = (workspace / "evidence-ledger.md").read_text(encoding="utf-8")
    if readiness == "job_ready" and "已确认" not in evidence:
        errors.append("job_ready 没有找到已确认的证据事实")

    resume_status = values.get("resume_status", "none").strip()
    resume_path = workspace / "resume-draft.md"
    if resume_status in {"draft", "verified"} and not resume_path.is_file():
        errors.append(f"resume_status={resume_status} 但缺少 resume-draft.md")
    if resume_status == "verified" and resume_path.is_file():
        resume_text = resume_path.read_text(encoding="utf-8-sig")
        claims = find_table(resume_text, {"claim_id", "evidence_id", "状态"})
        if not claims:
            errors.append("resume_status=verified 但 resume-draft.md 没有事实台账表")
        else:
            headers, rows = claims
            claim_index = headers.index("claim_id")
            evidence_index = headers.index("evidence_id")
            status_index = headers.index("状态")
            evidence_table = find_table(evidence, {"evidence_id", "状态"})
            known_evidence = set()
            if evidence_table:
                evidence_headers, evidence_rows = evidence_table
                evidence_id_index = evidence_headers.index("evidence_id")
                evidence_status_index = evidence_headers.index("状态")
                known_evidence = {
                    row[evidence_id_index].strip()
                    for row in evidence_rows
                    if row[evidence_id_index].strip() and row[evidence_status_index].strip() == "已确认"
                }
            unconfirmed = [
                row[claim_index] or f"row-{index}"
                for index, row in enumerate(rows, start=1)
                if not row[evidence_index].strip()
                or row[status_index].strip() != "已确认"
                or row[evidence_index].strip() not in known_evidence
            ]
            if unconfirmed:
                errors.append("verified 简历包含未确认事实：" + ", ".join(unconfirmed))

    payload = {
        "ok": not errors,
        "workspace": str(workspace),
        "phase": phase,
        "readiness_status": readiness,
        "gates": gates,
        "errors": errors,
        "warnings": warnings,
    }
    emit(payload, args.json)
    return 0 if not errors else 1


if __name__ == "__main__":
    raise SystemExit(main())

