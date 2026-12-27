from __future__ import annotations

import argparse
from collections import defaultdict
from datetime import date
from graphlib import CycleError, TopologicalSorter
from pathlib import Path
import re

from common import PAUSED, emit, find_table, key_values, parse_date, read_text, review_queue


REMEDIES = {
    "知识": "换一个具体例子讲清前置概念，再让你用自己的话解释",
    "操作": "拆出出错的操作，用新输入验证一个中间结果",
    "判断": "对照一个正例和一个反例，再换场景说明取舍",
    "验证": "针对漏检的情况设计一个能暴露错误的新测试",
    "沟通": "换一个听众，重新说明结果、风险与取舍",
    "AI依赖": "先独立做关键判断，再核验一份 AI 建议",
}
FAILED = {"未通过", "失败", "迁移失败", "fail", "failed"}
ASSISTED = {"提示下完成", "提示下通过", "看过示范", "部分通过", "修复待复测"}


def read_nodes(workspace: Path) -> dict[str, dict]:
    table = find_table(read_text(workspace / "domain-map.md"), {"node_id", "名称", "前置节点", "当前等级"})
    if not table:
        raise ValueError("domain-map.md 缺少节点表")
    headers, rows = table
    nodes = {}
    for cells in rows:
        row = dict(zip(headers, cells))
        node_id = row["node_id"]
        if not node_id:
            continue
        if node_id in nodes or not row["名称"]:
            raise ValueError(f"{node_id} 节点重复或缺少名称")
        level = re.fullmatch(r"([0-6])(?:\s*/\s*6)?", row["当前等级"] or "0")
        weight = row.get("岗位权重") or "3"
        minutes = row.get("预计分钟") or "15"
        if not level or weight not in {"1", "2", "3", "4", "5"} or not minutes.isdecimal() or int(minutes) < 1:
            raise ValueError(f"{node_id} 需要等级 0–6、岗位权重 1–5 和正整数预计分钟")
        deps = [
            part.strip() for part in re.split(r"[,，、;；]", row["前置节点"])
            if part.strip() not in {"", "无", "-", "—"}
        ]
        nodes[node_id] = {
            "node_id": node_id, "name": row["名称"], "type": row.get("类型", ""),
            "prerequisites": deps, "level": int(level[1]), "weight": int(weight),
            "weight_basis": row.get("权重依据") or "暂估", "estimated_minutes": int(minutes),
            "default_duration": not row.get("预计分钟"), "objective": row.get("可观察表现", ""),
        }
    return nodes


def unlocked_nodes(nodes: dict[str, dict], warnings: list[str]) -> set[str]:
    graph = TopologicalSorter({key: node["prerequisites"] for key, node in nodes.items()})
    try:
        graph.prepare()
    except CycleError as error:
        warnings.append("循环前置关系：" + " → ".join(error.args[1]))
    unlocked = set()
    # 只释放前置条件已满足且达到 3 级的节点，缺失或成环的分支保持锁定。
    while ready := graph.get_ready():
        for key in ready:
            if key not in nodes:
                warnings.append(f"前置节点 {key} 缺少定义")
                continue
            unlocked.add(key)
            if nodes[key]["level"] >= 3:
                graph.done(key)
    return unlocked


def group_items(nodes: dict[str, dict], workspace: Path, today: date, warnings: list[str]) -> dict:
    grouped = defaultdict(list)
    names = defaultdict(list)
    for key, node in nodes.items():
        names[node["name"]].append(key)
    for row in review_queue(workspace, today, warnings, include_paused=True):
        key = row.get("node_id") or row["能力"]
        if not row.get("node_id") and key not in nodes and len(names[key]) == 1:
            key = names[key][0]
        if key not in nodes:
            warnings.append(f"{row['item_id']} 无法唯一匹配节点，请补齐 node_id")
            continue
        grouped[key].append(row)
    return grouped


def recommend(node: dict, item: dict, today: date) -> dict | None:
    if item.get("状态", "").lower() in PAUSED:
        return None
    last = parse_date(item.get("最近练习", ""), today)
    due = parse_date(item.get("下次复习", ""), today)
    age = (today - last).days if last else None
    result = item.get("最近结果", "").lower()
    error = item.get("错误类型", "").replace(" ", "")
    failed = result in FAILED
    level = node["level"]
    reasons = []
    priority = 0
    if due and due <= today:
        priority = 300 + min((today - due).days, 14)
        reasons.append(f"复习已到期（{due}）")
        action = "换一个未见情境，无提示复测上次的关键判断或操作"
    elif failed and age is not None and age <= 7:
        priority = 200 + 7 - age
        reasons.append(f"最近一次未通过（{error or '原因待查'}）")
        action = REMEDIES.get(error, "用一条新输入定位上次的卡点，再针对性补练")
        if due:
            reasons.append(f"正式复测保留到 {due}")
    elif due:
        # 正式复测仍保留到未来日期。修复待复测项可以做不计入掌握的巩固练习，
        # 避免只有一个前置节点时学习流程停住。其他已排好复测的项目继续暂缓。
        if result == "修复待复测":
            priority = -100
            reasons.append(f"正式复测保留到 {due}")
            action = "做一条不计入掌握的巩固练习，换输入保持关键判断"
        else:
            return None
    elif failed or result in ASSISTED:
        priority = 100
        reasons.append(f"上次{result}，独立表现待验证")
        action = "用未见过的例子做一次无提示检查，再决定是否补讲"
    elif level >= 4:
        return None
    elif level <= 1:
        action = "先用熟悉的场景讲解原理和反例，再做一个小应用"
    elif level == 2:
        action = "撤去示范，换一组输入独立完成一个步骤"
    else:
        action = "换一个边界条件，独立操作并说明验证方法"

    if failed and due and due <= today:
        reasons.append(f"上次未通过（{error or '原因待查'}）")
        action = f"针对{error or '上次卡点'}做一次无提示变式复测"
    # 拉开优先组的间距，避免一次权重或新鲜度调整淹没到期项。
    freshness = 0 if age is None else min(age, 14)
    if age == 0 and priority == 0:
        freshness = -15
        action = "更换已练过的题型，" + action
    score = priority + 10 * node["weight"] + 4 * (4 - min(level, 4)) + freshness
    reasons.append(f"岗位权重 {node['weight']}/5（{node['weight_basis']}），当前等级 {level}/6")
    if last:
        reasons.append(f"上次练习 {last}，距今 {age} 天")
    duration = "默认预留" if node["default_duration"] else "预计"
    reasons.append(f"{duration} {node['estimated_minutes']} 分钟")
    return {
        **node, "score": score, "blocked_by": [], "reason": "。".join(reasons), "action": action,
        "item_id": item.get("item_id"), "source": item.get("来源"), "last_practice": str(last) if last else None,
        "last_result": item.get("最近结果"), "error_type": item.get("错误类型"),
        "previous_context": item.get("备注"), "review_due": str(due) if due else None,
    }


def select(workspace: Path, today: date, minutes: int | None, limit: int) -> dict:
    warnings = []
    progress = workspace / "progress.md"
    if minutes is None and progress.is_file():
        default = key_values(read_text(progress)).get("default_session_minutes")
        if default:
            if not default.isdecimal():
                raise ValueError("progress.md 的 default_session_minutes 应填正整数分钟")
            minutes = int(default)
    if minutes is not None and minutes <= 0:
        raise ValueError("本次可用分钟数必须是正整数")
    nodes = read_nodes(workspace)
    unlocked = unlocked_nodes(nodes, warnings)
    grouped = group_items(nodes, workspace, today, warnings)
    candidates, blocked, deferred = [], [], []
    for key, node in nodes.items():
        if key not in unlocked:
            unmet = [dep for dep in node["prerequisites"] if dep not in unlocked or nodes[dep]["level"] < 3]
            blocked.append({"node_id": key, "blocked_by": unmet})
            continue
        options = [recommend(node, item, today) for item in grouped[key] or [{}]]
        best = max((option for option in options if option), key=lambda x: x["score"], default=None)
        if best is None:
            continue
        if minutes is not None and best["estimated_minutes"] > minutes:
            deferred.append(best)
        else:
            candidates.append(best)

    candidates.sort(key=lambda x: -x["score"])
    deferred.sort(key=lambda x: -x["score"])
    if candidates:
        first = candidates[0]
        action = first["name"] + "。" + first["action"]
        if first["objective"]:
            action += "。本轮目标是" + first["objective"]
    elif deferred:
        action = f"用 {minutes} 分钟做「{deferred[0]['name']}」的一个小检查，完整任务留待时间充足时。"
    elif not nodes:
        action = "先做岗位基线诊断，建立首批知识节点。"
    elif blocked:
        action = "核查前置依赖和复测日期，优先修复缺失或循环引用。"
    else:
        action = "核对复习日程和岗位覆盖，查找尚缺的迁移或交付证据。"
    return {
        "ok": bool(candidates), "workspace": str(workspace), "today": today.isoformat(),
        "minutes": minutes, "next_action": action, "candidates": candidates[:limit],
        "blocked": blocked, "deferred": deferred, "warnings": warnings,
        "errors": [] if candidates else ["当前没有可安排的完整学习动作"],
    }


def main() -> int:
    parser = argparse.ArgumentParser(description="按前置条件、复习安排、岗位需求和时间推荐下一步")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--limit", type=int, default=3)
    parser.add_argument("--minutes", type=int, help="本次剩余分钟数，优先于工作区默认值")
    parser.add_argument("--today", type=date.fromisoformat, default=date.today(), help="按 YYYY-MM-DD 回放")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    try:
        payload = select(args.workspace.resolve(), args.today, args.minutes, max(1, args.limit))
    except (ValueError, OSError) as error:
        emit({"ok": False, "errors": [str(error)]}, args.json)
        return 1
    if args.json:
        emit(payload, True)
    else:
        print(payload["next_action"])
        for item in payload["candidates"]:
            source = item["source"] or item["item_id"] or item["node_id"]
            print(f"- {item['name']}（{source}） {item['reason']}")
        for item in payload["blocked"]:
            print(f"待解锁 {item['node_id']}，前置项 {', '.join(item['blocked_by'])}")
        if payload["deferred"]:
            deferred = payload["deferred"][0]
            print(f"另排时间：{deferred['name']}预计需要 {deferred['estimated_minutes']} 分钟")
        for warning in payload["warnings"]:
            print(f"请核查：{warning}")
    return 0 if payload["ok"] else 1


if __name__ == "__main__":
    raise SystemExit(main())

