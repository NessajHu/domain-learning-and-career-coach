from __future__ import annotations

import argparse
from datetime import date
import json
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory


SCRIPT_DIR = Path(__file__).resolve().parent


def run(name: str, workspace: Path, *extra: str) -> dict:
    command = [sys.executable, "-X", "utf8", "-B", str(SCRIPT_DIR / f"{name}.py"), str(workspace), *extra, "--json"]
    result = subprocess.run(command, capture_output=True, encoding="utf-8", errors="replace")
    if result.returncode not in {0, 1}:
        raise RuntimeError(f"{name} 运行失败：{result.stderr.strip()}")
    try:
        payload = json.loads(result.stdout)
    except json.JSONDecodeError as error:
        raise RuntimeError(f"{name} 没有返回 JSON：{result.stdout}") from error
    payload["returncode"] = result.returncode
    return payload


def replace_table(path: Path, required_header: str, rows: list[list[str]]) -> None:
    lines = path.read_text(encoding="utf-8-sig").splitlines()
    header_index = next(i for i, line in enumerate(lines) if required_header in line and "|" in line)
    start = header_index + 2
    end = start
    while end < len(lines) and "|" in lines[end] and lines[end].strip():
        end += 1
    rendered = ["| " + " | ".join(row) + " |" for row in rows]
    path.write_text("\n".join(lines[:start] + rendered + lines[end:]) + "\n", encoding="utf-8")


def update_progress(path: Path) -> None:
    text = path.read_text(encoding="utf-8-sig")
    text = text.replace("readiness_status: exploring", "readiness_status: job_ready")
    text = text.replace("resume_status: none", "resume_status: verified")
    path.write_text(text, encoding="utf-8")
    replace_table(path, "| 门禁 | 状态 |", [[gate, "通过", "smoke-evidence", "继续做真实迁移",] for gate in ["基础", "工作任务", "交付", "人机协作", "迁移", "沟通"]])


def main() -> int:
    parser = argparse.ArgumentParser(description="运行单领域学习与求职教练的全链路冒烟测试")
    parser.add_argument("parent", type=Path, help="临时测试目录的父目录")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    args.parent.resolve().mkdir(parents=True, exist_ok=True)

    with TemporaryDirectory(dir=args.parent.resolve(), prefix="skill-smoke-") as raw:
        workspace = Path(raw)
        init = subprocess.run(
            [sys.executable, "-X", "utf8", str(SCRIPT_DIR / "init_workspace.py"), str(workspace), "--domain", "AI 应用开发", "--role", "AI 应用工程师", "--level", "初级"],
            capture_output=True,
            encoding="utf-8",
            errors="replace",
        )
        if init.returncode:
            raise RuntimeError(init.stderr)

        replace_table(
            workspace / "domain-map.md",
            "| node_id |",
            [
                ["python-errors", "procedure", "服务异常处理", "模型调用", "", "能区分服务失败和资料不足", "mat-errors", "ex-errors", "task-errors", "1", "4", "20", "JD-01"],
                ["api-json", "knowledge", "API 与 JSON", "模型调用", "python-errors", "能解释请求和响应", "mat-api", "ex-api", "task-api", "0", "4", "15", "JD-01"],
            ],
        )
        replace_table(
            workspace / "learning-log.md",
            "| item_id |",
            [["learn-errors", "服务异常处理", "baseline", "active", "", "未通过", "2026-12-29", "首轮判断错误", "python-errors", "2026-12-27"]],
        )
        first = run("choose_next_node", workspace, "--today", "2026-12-27", "--minutes", "20")
        if first["candidates"][0]["node_id"] != "python-errors":
            raise RuntimeError("基线节点没有被选择")

        text = (workspace / "learning-log.md").read_text(encoding="utf-8")
        text = text.replace("| baseline | active |  | 未通过 |", "| baseline, remedial | active |  | 未通过 |")
        (workspace / "learning-log.md").write_text(text, encoding="utf-8")
        remedial = run("choose_next_node", workspace, "--today", "2026-12-27", "--minutes", "20")
        if not remedial["candidates"] or "最近一次未通过" not in remedial["candidates"][0]["reason"]:
            raise RuntimeError("失败项没有触发针对性补练")

        replace_table(
            workspace / "domain-map.md",
            "| node_id |",
            [
                ["python-errors", "procedure", "服务异常处理", "模型调用", "", "能区分服务失败和资料不足", "mat-errors", "ex-errors", "task-errors", "3", "4", "20", "JD-01"],
                ["api-json", "knowledge", "API 与 JSON", "模型调用", "python-errors", "能解释请求和响应", "mat-api", "ex-api", "task-api", "3", "4", "15", "JD-01"],
            ],
        )
        replace_table(
            workspace / "learning-log.md",
            "| item_id |",
            [["learn-errors", "服务异常处理", "transfer-01", "active", "", "独立通过", "2027-01-03", "新情境迁移", "python-errors", "2026-12-27"]],
        )
        unlocked = run("choose_next_node", workspace, "--today", "2026-12-27", "--minutes", "20")
        if unlocked["candidates"][0]["node_id"] != "api-json":
            raise RuntimeError("前置节点通过后没有解锁 API 与 JSON")

        replace_table(
            workspace / "evidence-ledger.md",
            "| evidence_id |",
            [["smoke-evidence", "2026-12-27", "迁移任务", "处理响应契约", "Python", "通过", "smoke", "已确认", "学习和项目证据"]],
        )
        resume = workspace / "resume-draft.md"
        resume_text = resume.read_text(encoding="utf-8-sig").replace("resume_status: none | draft | verified", "resume_status: verified")
        resume_text = resume_text.replace("| | | | 未确认 | | |", "| claim-1 | 受控响应契约练习 | smoke-evidence | 已确认 | 完成受控练习 | 生产系统经验 |")
        resume.write_text(resume_text, encoding="utf-8")
        replace_table(
            workspace / "capability-map.md",
            "| gate |",
            [[gate, "通过条件", "smoke-evidence", "smoke-reviewer", "合成数据", "通过"] for gate in ["基础", "工作任务", "交付", "人机协作", "迁移", "沟通"]],
        )
        update_progress(workspace / "progress.md")

        jd = workspace / "jd.txt"
        jd.write_text("负责模型接入、检索评估和 API 交付。", encoding="utf-8")
        collected = run("collect_jd", workspace, "--job-id", "job-smoke", "--company", "示例公司", "--role", "AI 应用工程师", "--level", "初级", "--region", "上海", "--text-file", str(jd), "--captured", "2026-12-27")
        if not collected["ok"]:
            raise RuntimeError("JD 采集失败")
        checked = run("validate_job_search", workspace)
        gates = run("check_gates", workspace)
        if not checked["ok"] or not gates["ready_for_applications"]:
            raise RuntimeError(f"求职门禁没有通过：{gates}")

        payload = {
            "ok": True,
            "workflow": ["baseline", "remedial", "unlock", "evidence", "verified_resume", "jd_capture", "gate_check"],
            "initial_node": first["candidates"][0]["node_id"],
            "remedial_action": remedial["next_action"],
            "unlocked_node": unlocked["candidates"][0]["node_id"],
            "jd_snapshot": collected["snapshot"],
            "ready_for_applications": gates["ready_for_applications"],
        }
        emit = json.dumps(payload, ensure_ascii=False, indent=2)
        print(emit)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
