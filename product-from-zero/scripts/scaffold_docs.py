#!/usr/bin/env python3
"""Scaffold docs/ and AGENTS.md for a product-from-zero project.

Usage:
    python scaffold_docs.py <project_dir> [--mode personal|full] [--force]

Creates:
    docs/, prototype/, references/
    docs/*.md from assets/*.template.md
    AGENTS.md from assets/AGENTS.template.md

Existing files are skipped unless --force is given.
"""

from __future__ import annotations

import argparse
import shutil
import sys
from pathlib import Path

# Windows 控制台常默认非 UTF-8 代码页；统一输出编码，避免中文提示乱码。
for _stream in (sys.stdout, sys.stderr):
    if hasattr(_stream, "reconfigure"):
        _stream.reconfigure(encoding="utf-8", errors="replace")

COMMON_MAPPING = {
    "DESIGN.template.md": "docs/DESIGN.md",
    "TASKS.template.md": "docs/TASKS.md",
    "CODING.template.md": "docs/CODING.md",
    "BACKLOG.template.md": "docs/BACKLOG.md",
    "CHANGELOG.template.md": "docs/CHANGELOG.md",
    "RUN.template.md": "docs/RUN.md",
    "ACCEPTANCE.template.md": "docs/ACCEPTANCE.md",
    "PROJECT_STATE.template.md": "docs/PROJECT_STATE.md",
    "AGENTS.template.md": "AGENTS.md",
}

MODE_MAPPING = {
    "personal": {
        "SPEC.template.md": "docs/SPEC.md",
    },
    "full": {
        "BRIEF.template.md": "docs/BRIEF.md",
        "PRD.template.md": "docs/PRD.md",
        "ARCHITECTURE.template.md": "docs/ARCHITECTURE.md",
    },
}


def build_mapping(mode: str) -> dict[str, str]:
    mapping = dict(MODE_MAPPING[mode])
    mapping.update(COMMON_MAPPING)
    return mapping


def fail(message: str, code: int = 2) -> int:
    print(f"错误：{message}", file=sys.stderr)
    return code


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Scaffold docs/ for a product-from-zero project."
    )
    parser.add_argument("project_dir", help="目标项目目录（必须已存在）")
    parser.add_argument(
        "--mode",
        choices=("personal", "full"),
        default="personal",
        help="personal = 自己用/单平台；full = 发布/多人用（默认 personal）",
    )
    parser.add_argument(
        "--force",
        action="store_true",
        help="覆盖已存在的文件（默认跳过）",
    )
    args = parser.parse_args()

    project = Path(args.project_dir).expanduser().resolve()
    if not project.exists():
        return fail(f"项目目录不存在：{project}")
    if not project.is_dir():
        return fail(f"目标不是目录：{project}")

    skill_root = Path(__file__).resolve().parent.parent
    assets_dir = skill_root / "assets"
    if not assets_dir.is_dir():
        return fail(f"找不到 assets 目录：{assets_dir}（skill 结构可能不完整）")

    mapping = build_mapping(args.mode)

    # 预检：所有模板必须存在，避免复制到一半失败
    missing = [src for src in mapping if not (assets_dir / src).is_file()]
    if missing:
        return fail("缺少模板文件：" + "、".join(missing))

    for folder in ("docs", "prototype", "references"):
        try:
            (project / folder).mkdir(parents=True, exist_ok=True)
        except OSError as exc:
            return fail(f"无法创建目录 {project / folder}：{exc}")

    created: list[Path] = []
    skipped: list[Path] = []
    failed: list[tuple[Path, str]] = []

    for src_name, dst_rel in mapping.items():
        src = assets_dir / src_name
        dst = project / dst_rel
        if dst.exists() and not args.force:
            skipped.append(dst)
            continue
        try:
            dst.parent.mkdir(parents=True, exist_ok=True)
            shutil.copyfile(src, dst)
        except OSError as exc:
            failed.append((dst, str(exc)))
            continue
        created.append(dst)

    print(f"项目：{project}")
    print(f"模式：{args.mode}")
    print(f"已创建 {len(created)} 个文件，跳过 {len(skipped)} 个已存在文件。")
    for path in created:
        print(f"  + {path.relative_to(project)}")
    if skipped:
        print("跳过（已存在，使用 --force 可覆盖）：")
        for path in skipped:
            print(f"  = {path.relative_to(project)}")
    if failed:
        for path, reason in failed:
            print(f"错误：写入 {path} 失败：{reason}", file=sys.stderr)
        return 1

    print("\n下一步：")
    print("1. 填写 docs/PROJECT_STATE.md 的当前 Gate")
    print("2. 按模板填写文档，不要删章节")
    print("3. 检查交叉一致性表，空格 = 缺口")
    return 0


if __name__ == "__main__":
    sys.exit(main())
