from __future__ import annotations

import json
import re
from datetime import date, timedelta
from pathlib import Path
from typing import Any

REQUIRED_FILES = [
    "progress.md",
    "capability-map.md",
    "learning-log.md",
    "task-log.md",
    "evidence-ledger.md",
    "job-search.md",
    "domain-map.md",
    "materials-registry.md",
    "assessment-blueprint.md",
    "difficulty-policy.md",
    "coverage-audit.md",
]
OPTIONAL_FILES = ["resume-draft.md"]


def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def section(text: str, heading: str) -> str:
    pattern = rf"(?ms)^## {re.escape(heading)}\s*$([\s\S]*?)(?=^## |\Z)"
    match = re.search(pattern, text)
    return match.group(1).strip() if match else ""


def split_table_row(line: str) -> list[str]:
    value = line.strip()
    if value.startswith("|"):
        value = value[1:]
    if value.endswith("|"):
        value = value[:-1]
    return [cell.strip().replace(r"\|", "|") for cell in re.split(r"(?<!\\)\|", value)]


def is_separator(line: str) -> bool:
    cells = split_table_row(line)
    return bool(cells) and all(re.fullmatch(r":?-{3,}:?", cell) for cell in cells)


def markdown_tables(text: str) -> list[tuple[list[str], list[list[str]]]]:
    lines = text.splitlines()
    tables: list[tuple[list[str], list[list[str]]]] = []
    index = 0
    while index < len(lines) - 1:
        if "|" not in lines[index] or "|" not in lines[index + 1]:
            index += 1
            continue
        headers = split_table_row(lines[index])
        if not is_separator(lines[index + 1]):
            index += 1
            continue
        rows: list[list[str]] = []
        # 仅给节点表和学习队列的旧数据行补齐新增的可选尾列。
        optional = set()
        if "当前等级" in headers:
            optional = {"岗位权重", "预计分钟", "权重依据"}
        elif "item_id" in headers:
            optional = {"node_id", "最近练习"}
        index += 2
        while index < len(lines) and "|" in lines[index] and lines[index].strip():
            row = split_table_row(lines[index])
            if len(row) < len(headers) and set(headers[len(row):]) <= optional:
                row.extend([""] * (len(headers) - len(row)))
            if len(row) == len(headers):
                rows.append(row)
            index += 1
        tables.append((headers, rows))
    return tables


def find_table(text: str, required_headers: set[str]) -> tuple[list[str], list[list[str]]] | None:
    for headers, rows in markdown_tables(text):
        if required_headers.issubset(set(headers)):
            return headers, rows
    return None


def key_values(text: str) -> dict[str, str]:
    values: dict[str, str] = {}
    for line in text.splitlines():
        match = re.match(r"^([A-Za-z_][A-Za-z0-9_-]*):\s*(.*)$", line.strip())
        if match:
            values[match.group(1)] = match.group(2).strip()
    return values


def meaningful_section(text: str, heading: str) -> bool:
    body = section(text, heading)
    if not body:
        return False
    ignored = {"", "-", "<!-- 只写一个可执行动作，不写待办清单。 -->"}
    return any(line.strip() not in ignored for line in body.splitlines())


def parse_date(value: str, today: date | None = None) -> date | None:
    today = today or date.today()
    value = value.strip()
    if not value:
        return None
    if value in {"今天", "today", "已到期", "due"}:
        return today
    if value in {"明天", "tomorrow"}:
        return today + timedelta(days=1)
    for pattern in (r"^(\d{4})-(\d{1,2})-(\d{1,2})$", r"^(\d{4})/(\d{1,2})/(\d{1,2})$"):
        match = re.match(pattern, value)
        if match:
            try:
                return date(int(match.group(1)), int(match.group(2)), int(match.group(3)))
            except ValueError:
                return None
    return None


PAUSED = {"paused", "暂停", "已暂停"}


def review_queue(workspace: Path, today: date, warnings: list[str], *, include_paused=False) -> list[dict[str, str]]:
    path = workspace / "learning-log.md"
    if not path.is_file():
        warnings.append("缺少 learning-log.md，无法读取复习记录")
        return []
    table = find_table(read_text(path), {"item_id", "能力", "状态", "下次复习"})
    if not table:
        warnings.append("没有找到学习项队列表")
        return []

    headers, rows = table
    items = {}
    for cells in rows:
        item = dict(zip(headers, cells))
        item_id = item["item_id"]
        if not item_id:
            continue
        if item_id in items:
            warnings.append(f"{item_id} 在队列中重复，采用最后一行")
        items[item_id] = item

    active = []
    for item_id, item in items.items():
        status = item["状态"].lower()
        if status in {"archived", "已归档"} or (status in PAUSED and not include_paused):
            continue
        for field in ("最近练习", "下次复习"):
            if not item.get(field):
                continue
            parsed = parse_date(item[field], today)
            if not parsed or (field == "最近练习" and parsed > today):
                warnings.append(f"{item_id} 的{field}日期无效，已忽略该日期")
                item[field] = ""
            elif item[field] in {"今天", "明天", "today", "tomorrow", "due", "已到期"}:
                warnings.append(f"{item_id} 的{field}使用相对日期，建议写入固定日期")
        active.append(item)
    return active


def emit(payload: dict[str, Any], as_json: bool = False) -> None:
    if as_json:
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        return
    if payload.get("ok") is True:
        print("通过")
    elif payload.get("ok") is False:
        print("发现问题")
    for key, value in payload.items():
        if key == "ok":
            continue
        if isinstance(value, list):
            print(f"{key}:")
            for item in value:
                print(f"- {item}")
        else:
            print(f"{key}: {value}")

