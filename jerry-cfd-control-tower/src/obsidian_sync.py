#!/usr/bin/env python3
"""
obsidian_sync.py — Combination_Jerry_CFD 管控中枢自动同步脚本

功能：
1. 从 jerry-cfd-control-tower/ 同步 RVM 归档到 Obsidian
2. 查询 Notion 状态，刷新 Obsidian 项目总览和 Agent 启动协议
3. 生成/追加开发日志条目
4. 自动 git add + commit + push

使用方式：
    python3 obsidian_sync.py [--phase N] [--title "Phase Title"] [--no-git]
"""

from __future__ import annotations

import argparse
import os
import re
import shutil
import subprocess
import sys
from datetime import datetime
from pathlib import Path

# ─────────────────────────────────────────────
#  路径配置
# ─────────────────────────────────────────────
PROJECT_ROOT   = Path("/Users/Zhuanz/Documents/Combination_Jerry_CFD")
CONTROL_TOWER  = PROJECT_ROOT / "jerry-cfd-control-tower"
WORKBENCH      = PROJECT_ROOT / "cfd-ai-workbench"
OBSIDIAN_VAULT = Path("/Users/Zhuanz/Documents/Obsidian Vault")
OBSIDIAN_CFD   = OBSIDIAN_VAULT / "Combination_Jerry_CFD"

sys.path.insert(0, str(CONTROL_TOWER / "src"))

# ─────────────────────────────────────────────
#  Notion 查询
# ─────────────────────────────────────────────
def get_notion_state() -> dict:
    """Query Notion and return a snapshot of phase/task state."""
    try:
        from notion_client import NotionClient
        from dotenv import load_dotenv
        load_dotenv(CONTROL_TOWER / "src" / ".env")
        client = NotionClient()

        db_phases = os.environ.get("DB_PHASES_ID")
        db_tasks  = os.environ.get("DB_TASKS_ID")

        phases = []
        for p in client.query_database(db_phases).get("results", []):
            title = p["properties"]["title"]["title"]
            if title:
                name  = title[0]["plain_text"]
                state = (p["properties"].get("Automation State", {})
                         .get("select", {}) or {}).get("name", "N/A")
                phases.append({"name": name, "state": state})

        tasks_done = tasks_pending = 0
        for t in client.query_database(db_tasks).get("results", []):
            title = t["properties"]["title"]["title"]
            if not title:
                continue
            status = ((t["properties"].get("Status", {}).get("select") or {})
                      .get("name", ""))
            if status == "Done":
                tasks_done += 1
            else:
                tasks_pending += 1

        return {"phases": phases, "tasks_done": tasks_done, "tasks_pending": tasks_pending}
    except Exception as e:
        print(f"  ⚠️  Notion query failed: {e}")
        return {"phases": [], "tasks_done": 0, "tasks_pending": 0}


# ─────────────────────────────────────────────
#  RVM 同步
# ─────────────────────────────────────────────
def sync_rvms() -> int:
    rvm_dir = OBSIDIAN_CFD / "03_RVM归档"
    rvm_dir.mkdir(parents=True, exist_ok=True)
    count = 0
    for rvm in CONTROL_TOWER.glob("RVM_*.md"):
        dest = rvm_dir / rvm.name
        shutil.copy2(rvm, dest)
        count += 1
    print(f"  ✅ Synced {count} RVM files to Obsidian")
    return count


# ─────────────────────────────────────────────
#  项目总览刷新
# ─────────────────────────────────────────────
def refresh_overview(state: dict) -> None:
    overview_path = OBSIDIAN_CFD / "00_项目总览.md"
    if not overview_path.exists():
        print("  ⚠️  00_项目总览.md not found, skipping")
        return

    content = overview_path.read_text(encoding="utf-8")
    now_str = datetime.now().strftime("%Y-%m-%d %H:%M")

    # Build new progress table
    table_lines = ["| Phase | 名称 | 状态 |", "|-------|------|------|"]
    icon_map = {"Blocked": "✅", "Autopilot Ready": "🚀", "In Progress": "🔄"}
    for p in state["phases"]:
        icon = icon_map.get(p["state"], "⬜")
        short = p["name"][:50]
        table_lines.append(f"| — | {short} | {icon} {p['state']} |")
    table_lines.append("")
    table_lines.append(f"**任务统计**: {state['tasks_done']} Done / {state['tasks_pending']} Pending")
    new_table = "\n".join(table_lines)

    # Replace AUTO-UPDATED block
    content = re.sub(
        r"<!-- AUTO-UPDATED by obsidian_sync\.py -->.*?(?=\n---|\Z)",
        f"<!-- AUTO-UPDATED by obsidian_sync.py -->\n\n{new_table}\n",
        content, flags=re.DOTALL
    )
    # Update timestamp
    content = re.sub(
        r"> \*\*最后更新\*\*:.*",
        f"> **最后更新**: {now_str} (by obsidian_sync.py)",
        content
    )
    overview_path.write_text(content, encoding="utf-8")
    print(f"  ✅ Refreshed 00_项目总览.md")


# ─────────────────────────────────────────────
#  Agent 启动协议刷新
# ─────────────────────────────────────────────
def refresh_bootstrap(phase: int | None, title: str | None) -> None:
    bootstrap = OBSIDIAN_CFD / "04_Agent启动协议.md"
    if not bootstrap.exists():
        print("  ⚠️  04_Agent启动协议.md not found, skipping")
        return

    content = bootstrap.read_text(encoding="utf-8")
    now_str = datetime.now().strftime("%Y-%m-%d")

    if phase and title:
        new_last = f"**最后完成**: Phase {phase} — {title} ({now_str})"
        content = re.sub(
            r"\*\*最后完成\*\*:.*",
            new_last,
            content
        )

    bootstrap.write_text(content, encoding="utf-8")
    print(f"  ✅ Refreshed 04_Agent启动协议.md")


# ─────────────────────────────────────────────
#  开发日志写入
# ─────────────────────────────────────────────
def write_devlog(phase: int, title: str, notes: str = "") -> Path:
    devlog_dir = OBSIDIAN_CFD / "01_开发日志"
    devlog_dir.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d")
    filename  = f"{date_str}_Phase{phase}_{title.replace(' ', '_')[:30]}.md"
    log_path  = devlog_dir / filename

    content = f"""# 开发日志：Phase {phase} — {title}

- **日期**: {date_str}
- **Agent**: Antigravity / Claude
- **Phase**: {phase}

## 变更摘要

{notes if notes else "（由 obsidian_sync.py 自动生成，请补充详情）"}

## RVM 归档

- [[03_RVM归档/RVM_CFD_SubPhase{phase}]]

## 下一步

待定。
"""
    log_path.write_text(content, encoding="utf-8")
    print(f"  ✅ Dev log written: {filename}")
    return log_path


# ─────────────────────────────────────────────
#  Git Auto-commit
# ─────────────────────────────────────────────
def git_commit(phase: int | None, title: str | None) -> None:
    msg = f"Phase {phase}: {title} [auto-commit]" if phase and title else "Auto-sync: Obsidian + code update"
    try:
        subprocess.run(["git", "add", "-A"], cwd=PROJECT_ROOT, check=True, capture_output=True)
        result = subprocess.run(
            ["git", "commit", "-m", msg],
            cwd=PROJECT_ROOT, capture_output=True, text=True
        )
        if result.returncode == 0:
            print(f"  ✅ Git commit: {msg}")
            push = subprocess.run(["git", "push", "origin", "main"],
                                  cwd=PROJECT_ROOT, capture_output=True, text=True)
            if push.returncode == 0:
                print("  ✅ Git push to origin/main")
            else:
                print(f"  ⚠️  Git push failed: {push.stderr.strip()}")
        else:
            print(f"  ℹ️  Nothing to commit ({result.stdout.strip()})")
    except Exception as e:
        print(f"  ⚠️  Git error: {e}")


# ─────────────────────────────────────────────
#  Main
# ─────────────────────────────────────────────
def main() -> None:
    parser = argparse.ArgumentParser(description="Sync CFD project to Obsidian + GitHub")
    parser.add_argument("--phase", type=int, default=None, help="Phase number just completed")
    parser.add_argument("--title", type=str, default=None, help="Phase title")
    parser.add_argument("--notes", type=str, default="", help="Dev log notes")
    parser.add_argument("--no-git", action="store_true", help="Skip git commit")
    args = parser.parse_args()

    print("\n🔄 Obsidian Sync Starting...\n")

    # 1. Sync RVMs
    sync_rvms()

    # 2. Query Notion
    print("  📡 Querying Notion...")
    state = get_notion_state()

    # 3. Refresh overview
    refresh_overview(state)

    # 4. Refresh bootstrap
    refresh_bootstrap(args.phase, args.title)

    # 5. Write dev log
    if args.phase and args.title:
        write_devlog(args.phase, args.title, args.notes)

    # 6. Git commit
    if not args.no_git:
        git_commit(args.phase, args.title)

    print("\n✅ Obsidian Sync Complete!\n")


if __name__ == "__main__":
    main()
