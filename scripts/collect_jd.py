from __future__ import annotations

import argparse
from datetime import date
from html.parser import HTMLParser
from pathlib import Path
import re
from urllib.request import Request, urlopen

from common import emit, find_table, read_text


class TextExtractor(HTMLParser):
    def __init__(self) -> None:
        super().__init__()
        self._skip = 0
        self.parts: list[str] = []

    def handle_starttag(self, tag: str, attrs: list[tuple[str, str | None]]) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"}:
            self._skip += 1

    def handle_endtag(self, tag: str) -> None:
        if tag.lower() in {"script", "style", "noscript", "svg"} and self._skip:
            self._skip -= 1

    def handle_data(self, data: str) -> None:
        if not self._skip:
            value = re.sub(r"\s+", " ", data).strip()
            if value:
                self.parts.append(value)


def html_to_text(content: str) -> str:
    parser = TextExtractor()
    parser.feed(content)
    return "\n".join(parser.parts)


def fetch(url: str) -> str:
    request = Request(url, headers={"User-Agent": "domain-learning-career-coach/1.0"})
    with urlopen(request, timeout=20) as response:
        raw = response.read()
        charset = response.headers.get_content_charset() or "utf-8"
    content = raw.decode(charset, errors="replace")
    return html_to_text(content)


def append_job(path: Path, row: list[str]) -> None:
    text = read_text(path)
    table = find_table(text, {"job_id", "公司", "岗位", "职级", "地区", "来源", "发布或抓取日期", "状态"})
    if not table:
        raise ValueError("job-search.md 缺少目标岗位表")
    headers, rows = table
    job_index = headers.index("job_id")
    if any(cells[job_index] == row[0] for cells in rows):
        raise ValueError(f"job_id 已存在：{row[0]}")

    lines = text.splitlines()
    header_line = next(i for i, line in enumerate(lines) if "|" in line and "job_id" in line and "公司" in line)
    end = header_line + 2
    while end < len(lines) and "|" in lines[end] and lines[end].strip():
        end += 1
    rendered = "| " + " | ".join(row) + " |"
    lines.insert(end, rendered)
    path.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    parser = argparse.ArgumentParser(description="采集并登记一条可追溯 JD 来源")
    parser.add_argument("workspace", type=Path)
    parser.add_argument("--job-id", required=True)
    parser.add_argument("--company", required=True)
    parser.add_argument("--role", required=True)
    parser.add_argument("--level", default="未标明")
    parser.add_argument("--region", default="未标明")
    source = parser.add_mutually_exclusive_group(required=True)
    source.add_argument("--url")
    source.add_argument("--text-file", type=Path)
    parser.add_argument("--published", default="")
    parser.add_argument("--captured", default=date.today().isoformat())
    parser.add_argument("--status", default="候选")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args()
    workspace = args.workspace.resolve()
    try:
        if args.url:
            source_url = args.url
            body = fetch(args.url)
        else:
            source_path = args.text_file.resolve()
            source_url = str(source_path)
            body = source_path.read_text(encoding="utf-8-sig")
        if not body.strip():
            raise ValueError("JD 来源内容为空")
        sources = workspace / "sources"
        sources.mkdir(exist_ok=True)
        snapshot = sources / f"jd-{args.job_id}-{args.captured}.md"
        if snapshot.exists():
            raise ValueError(f"来源快照已存在：{snapshot.name}")
        snapshot.write_text(
            "# JD 来源快照\n\n"
            f"job_id: {args.job_id}\n"
            f"source_url: {source_url}\n"
            f"captured_at: {args.captured}\n"
            f"published_at: {args.published or '未知'}\n"
            "source_type: 官方 JD 或用户提供文本\n\n"
            "## 原始文本\n\n" + body.strip() + "\n",
            encoding="utf-8",
        )
        append_job(
            workspace / "job-search.md",
            [args.job_id, args.company, args.role, args.level, args.region, source_url, args.captured, args.status],
        )
    except (OSError, ValueError, TimeoutError) as error:
        emit({"ok": False, "errors": [str(error)]}, args.json)
        return 1
    payload = {
        "ok": True,
        "job_id": args.job_id,
        "source_url": source_url,
        "captured_at": args.captured,
        "snapshot": str(snapshot),
    }
    emit(payload, args.json)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
