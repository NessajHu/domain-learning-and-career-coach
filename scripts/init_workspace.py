from __future__ import annotations

import argparse
from datetime import date
from pathlib import Path
import sys

from common import OPTIONAL_FILES, REQUIRED_FILES


def main() -> int:
    parser = argparse.ArgumentParser(description="初始化单领域学习与求职工作区")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--domain", default="")
    parser.add_argument("--role", default="")
    parser.add_argument("--level", default="")
    parser.add_argument("--force", action="store_true", help="允许覆盖已有模板文件")
    args = parser.parse_args()

    skill_root = Path(__file__).resolve().parent.parent
    template_root = skill_root / "templates"
    workspace = args.workspace.resolve()
    workspace.mkdir(parents=True, exist_ok=True)

    for directory in ("sessions", "tasks", "projects", "interviews", "sources"):
        (workspace / directory).mkdir(exist_ok=True)

    copied: list[str] = []
    skipped: list[str] = []
    for name in REQUIRED_FILES:
        source = template_root / name
        destination = workspace / name
        if not source.exists():
            print(f"缺少模板：{source}", file=sys.stderr)
            return 2
        if destination.exists() and not args.force:
            skipped.append(name)
            continue
        content = source.read_text(encoding="utf-8")
        if name == "progress.md":
            content = content.replace("last_updated:\n", f"last_updated: {date.today().isoformat()}\n")
            content = content.replace("current_phase:\n", "current_phase: 目标收敛\n")
            content = content.replace("target_domain:\n", f"target_domain: {args.domain}\n")
            content = content.replace("primary_role:\n", f"primary_role: {args.role}\n")
            content = content.replace("target_level:\n", f"target_level: {args.level}\n")
            content = content.replace("resume_status: none | draft | verified", "resume_status: none")
            content = content.replace("readiness_status: exploring | learning | practicing | gate_review | job_ready", "readiness_status: exploring")
            content = content.replace("<!-- 只写一个可执行动作，不写待办清单。 -->", "先完成目标收敛和基线诊断。")
        destination.write_text(content, encoding="utf-8")
        copied.append(name)

    for name in OPTIONAL_FILES:
        source = template_root / name
        destination = workspace / name
        if not source.exists():
            print(f"缺少可选模板：{source}", file=sys.stderr)
            return 2
        if destination.exists():
            skipped.append(name)
            continue
        destination.write_text(source.read_text(encoding="utf-8"), encoding="utf-8")
        copied.append(name)

    print(f"工作区已初始化：{workspace}")
    print(f"已创建：{len(copied)} 个文件")
    if skipped:
        print("已保留已有文件：" + ", ".join(skipped))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

