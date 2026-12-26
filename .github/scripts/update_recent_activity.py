#!/usr/bin/env python3
"""自动从 GitHub Public Events API 拉取近期动态并更新 README.md 锚点区块。

仅使用 Python 标准库；网络异常或 API 失败时保持原 README 不变。
"""
from __future__ import annotations

import argparse
from datetime import datetime
import json
import os
from pathlib import Path
import re
import sys
import urllib.error
import urllib.request

START_MARKER = "<!-- RECENT_ACTIVITY:START -->"
END_MARKER = "<!-- RECENT_ACTIVITY:END -->"


def format_date(iso_str: str) -> str:
    if not iso_str:
        return ""
    try:
        dt = datetime.fromisoformat(iso_str.replace("Z", "+00:00"))
        return dt.strftime("%Y-%m-%d")
    except ValueError:
        return iso_str[:10]


def format_event(event: dict) -> str | None:
    etype = event.get("type", "")
    repo = (event.get("repo") or {}).get("name", "")
    if not repo:
        return None
    repo_link = f"[{repo}](https://github.com/{repo})"
    payload = event.get("payload") or {}
    date = format_date(event.get("created_at", ""))
    prefix = f"`{date}` " if date else ""

    if etype == "PushEvent":
        size = payload.get("size")
        if size is None:
            size = len(payload.get("commits") or [])
        count_text = f"（{size} 次提交）" if size else ""
        return f"- {prefix}推送代码至 {repo_link}{count_text}"

    if etype == "CreateEvent":
        ref_type = payload.get("ref_type", "repository")
        ref = payload.get("ref") or ""
        if ref_type == "repository":
            return f"- {prefix}新建仓库 {repo_link}"
        if ref_type == "branch":
            return f"- {prefix}在 {repo_link} 创建分支 `{ref}`"
        if ref_type == "tag":
            return f"- {prefix}在 {repo_link} 创建标签 `{ref}`"
        return f"- {prefix}在 {repo_link} 创建 {ref_type}"

    if etype == "ReleaseEvent":
        action = payload.get("action", "published")
        tag = (payload.get("release") or {}).get("tag_name", "")
        if action == "published" and tag:
            return f"- {prefix}发布 {repo_link} 版本 `{tag}`"
        return f"- {prefix}更新 {repo_link} 发布信息"

    if etype == "PullRequestEvent":
        action = payload.get("action", "")
        pr = payload.get("pull_request") or {}
        num = pr.get("number")
        title = (pr.get("title") or "").strip()
        if action == "opened" and num:
            return f"- {prefix}提交 PR #{num} 至 {repo_link}：{title}"
        if action == "closed" and pr.get("merged") and num:
            return f"- {prefix}合并 PR #{num} 至 {repo_link}：{title}"
        return None

    if etype == "IssuesEvent":
        action = payload.get("action", "")
        issue = payload.get("issue") or {}
        num = issue.get("number")
        title = (issue.get("title") or "").strip()
        if action == "opened" and num:
            return f"- {prefix}在 {repo_link} 提交 Issue #{num}：{title}"
        if action == "closed" and num:
            return f"- {prefix}关闭 {repo_link} Issue #{num}：{title}"
        return None

    return None


def fetch_events(username: str, token: str | None = None) -> list[dict]:
    url = f"https://api.github.com/users/{username}/events/public?per_page=30"
    headers = {
        "Accept": "application/vnd.github+json",
        "User-Agent": "yeyunbingyang-profile-updater",
    }
    if token:
        headers["Authorization"] = f"Bearer {token}"
    req = urllib.request.Request(url, headers=headers)
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def build_lines(events: list[dict], limit: int) -> list[str]:
    lines: list[str] = []
    for ev in events:
        if not isinstance(ev, dict):
            continue
        line = format_event(ev)
        if line and line not in lines:
            lines.append(line)
        if len(lines) >= limit:
            break
    return lines


def replace_section(content: str, lines: list[str]) -> str:
    pattern = re.compile(
        re.escape(START_MARKER) + r".*?" + re.escape(END_MARKER),
        re.DOTALL,
    )
    if not pattern.search(content):
        raise ValueError(f"未在 README 中找到锚点 {START_MARKER} ... {END_MARKER}")
    body = "\n".join(lines) if lines else "- 暂无近期公开动态"
    replacement = f"{START_MARKER}\n{body}\n{END_MARKER}"
    return pattern.sub(replacement, content, count=1)


def main() -> int:
    parser = argparse.ArgumentParser(description="更新 GitHub Profile README 近期动态")
    parser.add_argument("--readme", type=Path, default=Path("README.md"))
    parser.add_argument("--username", default="yeyunbingyang")
    parser.add_argument("--limit", type=int, default=5)
    parser.add_argument("--mock-json", type=Path, help="离线测试用 JSON 事件文件路径")
    parser.add_argument("--dry-run", action="store_true", help="仅预览输出，不写回文件")
    args = parser.parse_args()

    if not args.readme.is_file():
        print(f"错误：找不到 README 文件：{args.readme}", file=sys.stderr)
        return 1

    try:
        if args.mock_json:
            events = json.loads(args.mock_json.read_text(encoding="utf-8"))
        else:
            token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN")
            events = fetch_events(args.username, token)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError, OSError) as exc:
        print(f"提示：拉取事件失败，保持原 README 不变：{exc}", file=sys.stderr)
        return 0

    lines = build_lines(events, max(1, args.limit))
    if not lines:
        print("提示：未解析到符合条件的新动态，保持原 README 不变。")
        return 0

    original = args.readme.read_text(encoding="utf-8")
    try:
        updated = replace_section(original, lines)
    except ValueError as exc:
        print(f"错误：{exc}", file=sys.stderr)
        return 1

    if args.dry_run:
        print("=== DRY RUN 生成的近期动态 ===")
        print("\n".join(lines))
        return 0

    if updated == original:
        print("近期动态无变化，无需写入。")
        return 0

    args.readme.write_text(updated, encoding="utf-8")
    print(f"已更新 {args.readme}，共写入 {len(lines)} 条近期动态。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
