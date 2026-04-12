#!/usr/bin/env python3
"""
devlog_writer.py — 结构化开发日志自动生成器

在每次 Phase 完成后，生成一份标准化的开发日志 Markdown 文件，
并归档到 Obsidian Vault 的 01_开发日志/ 目录。

使用方式：
    python3 devlog_writer.py --phase 9 --title "Obsidian集成" \\
        --files "obsidian_sync.py,04_Agent启动协议.md" \\
        --decisions "选择本地文件同步而非插件API，以避免Obsidian版本依赖" \\
        --tests "obsidian_sync.py --no-git 执行成功，文件结构验证通过"
"""

from __future__ import annotations

import argparse
from datetime import datetime
from pathlib import Path


OBSIDIAN_CFD = Path("/Users/Zhuanz/Documents/Obsidian Vault/Combination_Jerry_CFD")


def write_devlog(
    phase: int,
    title: str,
    changed_files: list[str],
    decisions: str,
    test_results: str,
    next_steps: str,
) -> Path:
    devlog_dir = OBSIDIAN_CFD / "01_开发日志"
    devlog_dir.mkdir(parents=True, exist_ok=True)

    date_str = datetime.now().strftime("%Y-%m-%d")
    time_str = datetime.now().strftime("%H:%M")
    safe_title = title.replace(" ", "_").replace("/", "-")[:35]
    filename = f"{date_str}_Phase{phase}_{safe_title}.md"
    log_path = devlog_dir / filename

    files_md = "\n".join(f"- `{f}`" for f in changed_files) if changed_files else "- （未指定）"
    next_md = next_steps if next_steps else "- 按 Notion Control Tower 获取下一个 Ready 任务"

    content = f"""# 开发日志：Phase {phase} — {title}

| 字段 | 值 |
|------|----|
| **日期** | {date_str} |
| **时间** | {time_str} |
| **Agent** | Antigravity / Claude |
| **Phase** | Phase {phase} |

---

## 📁 变更文件

{files_md}

---

## 🧠 关键决策

{decisions if decisions else "（无特别说明）"}

---

## 🧪 测试结果

{test_results if test_results else "（未记录）"}

---

## ⏭️ 下一步

{next_md}

---

## 📎 关联文档

- [[../03_RVM归档/RVM_CFD_SubPhase{phase}]]
- [[../04_Agent启动协议]]
- [[../00_项目总览]]
"""
    log_path.write_text(content, encoding="utf-8")
    print(f"✅ Dev log written: {log_path}")
    return log_path


def main() -> None:
    parser = argparse.ArgumentParser(description="Write a structured dev log to Obsidian")
    parser.add_argument("--phase", type=int, required=True)
    parser.add_argument("--title", type=str, required=True)
    parser.add_argument("--files", type=str, default="", help="Comma-separated file list")
    parser.add_argument("--decisions", type=str, default="")
    parser.add_argument("--tests", type=str, default="")
    parser.add_argument("--next", type=str, default="")
    args = parser.parse_args()

    files = [f.strip() for f in args.files.split(",") if f.strip()]
    write_devlog(
        phase=args.phase,
        title=args.title,
        changed_files=files,
        decisions=args.decisions,
        test_results=args.tests,
        next_steps=args.next,
    )


if __name__ == "__main__":
    main()
