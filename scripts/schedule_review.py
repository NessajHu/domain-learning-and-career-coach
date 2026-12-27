from __future__ import annotations

import argparse
from datetime import date, timedelta
from pathlib import Path

from common import emit, parse_date, review_queue


def main() -> int:
    parser = argparse.ArgumentParser(description="查询学习项的到期复习")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--today", default="", help="使用 YYYY-MM-DD 覆盖今天")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    path = workspace / "learning-log.md"
    if not path.exists():
        emit({"ok": False, "errors": ["缺少 learning-log.md"]}, args.json)
        return 1

    today = parse_date(args.today) if args.today else date.today()
    if today is None:
        emit({"ok": False, "errors": ["--today 日期格式无效"]}, args.json)
        return 1
    warnings: list[str] = []
    due: list[dict[str, str]] = []
    upcoming: list[dict[str, str]] = []
    end_date = today + timedelta(days=max(args.days, 0))
    for row in review_queue(workspace, today, warnings):
        due_value = row["下次复习"]
        review_date = parse_date(due_value, today)
        record = {
            "item_id": row["item_id"],
            "ability": row["能力"],
            "status": row["状态"],
            "review_due": due_value,
        }
        if review_date is None:
            continue
        if review_date <= today:
            due.append(record)
        elif review_date <= end_date:
            upcoming.append(record)

    payload = {
        "ok": True,
        "today": today.isoformat(),
        "due": due,
        "upcoming": upcoming,
        "warnings": warnings,
    }
    emit(payload, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

