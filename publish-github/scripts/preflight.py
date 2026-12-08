#!/usr/bin/env python3
"""发布到 GitHub 之前的项目预检。

如果根目录是 Git 仓库，只检查 Git 实际会提交的文件（已跟踪 + 未跟踪但未忽略）。
否则遍历整个目录树。

发现分为 阻塞 / 警告 / 提示。存在阻塞时退出码为 2；使用 --strict 且存在警告时退出码为 1。
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import os
import re
import subprocess
import sys
from pathlib import Path, PurePosixPath
from urllib.parse import unquote

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

# 目录遍历时跳过的目录；Git 模式下不跳过，以便发现被误跟踪的构建产物
SKIP_DIRS = {
    ".git", "node_modules", "target", "dist", "build", "out", ".next", ".nuxt",
    ".svelte-kit", ".venv", "venv", "env", "__pycache__", ".pytest_cache",
    ".mypy_cache", ".ruff_cache", ".idea", ".vscode", "coverage", "htmlcov",
    "Pods", "DerivedData", ".gradle", ".turbo", ".parcel-cache",
}
# 构建或依赖目录：存在但未被忽略时要提醒
BUILD_DIRS = {
    "node_modules", "target", "dist", "build", "out", ".next", ".nuxt",
    ".svelte-kit", ".venv", "venv", "__pycache__", "coverage", "htmlcov",
    "Pods", "DerivedData", ".gradle", ".turbo", ".parcel-cache",
}

# 明显的凭据文件
SECRET_FILENAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "credentials.json", "service-account.json", ".netrc", ".npmrc",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
}
SECRET_GLOBS = ["*.pem", "*.key", "*.p12", "*.pfx", "*.jks", "*.keystore", "*.kdbx", "*.ppk"]
SAFE_ENV = {".env.example", ".env.sample", ".env.template", ".env.dist", ".env.test.example"}

# 内容中的密钥模式；严重级别按误报成本设定
SECRET_PATTERNS = [
    ("github-token", re.compile(r"\b(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{22,})\b"), "blocker"),
    ("aws-access-key", re.compile(r"\bAKIA[0-9A-Z]{16}\b"), "blocker"),
    ("private-key", re.compile("-----BEGIN (?:RSA |EC |DSA |OPENSSH )?" + "PRIVATE KEY-----"), "blocker"),
    ("slack-token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}\b"), "blocker"),
    ("google-api-key", re.compile(r"\bAIza[0-9A-Za-z_-]{35}\b"), "blocker"),
    ("openai-key", re.compile(r"\bsk-[A-Za-z0-9]{20,}\b"), "warning"),
    ("generic-secret", re.compile(
        r"(?i)\b(?:api[_-]?key|secret|passwd|password|access[_-]?token)\b"
        r"\s*[:=]\s*['\"][^'\"]{8,}['\"]"
    ), "warning"),
]
# 个人绝对路径：Windows 用户目录、macOS 的 /Users、Linux 的 /home
PERSONAL_PATH = re.compile(
    r"(?i)(?:[A-Z]:[\\/]Users[\\/][A-Za-z0-9._-]+(?:[\\/]|\b)"
    r"|/(?:Users|home)/[A-Za-z0-9._-]+(?:/|\b))"
)
MD_LINK = re.compile(r"!?\[[^\]]*\]\(([^)\s]+)(?:\s+[\"'][^\"']*[\"'])?\)")
HTML_ATTR = re.compile(r"<(?:img|source)\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)

MAX_CONTENT_SCAN = 5000
MAX_SCAN_BYTES = 2 * 1024 * 1024

SEVERITY_ORDER = ("blocker", "warning", "info")
SEVERITY_LABELS = {"blocker": "阻塞", "warning": "警告", "info": "提示"}


def run(cmd):
    return subprocess.run(cmd, capture_output=True)


def list_files(root):
    """返回 (相对 POSIX 路径列表, 是否是 Git 仓库)。"""
    probe = run(["git", "-C", str(root), "rev-parse", "--is-inside-work-tree"])
    if probe.returncode == 0 and probe.stdout.decode("utf-8", "replace").strip() == "true":
        listing = run([
            "git", "-C", str(root), "ls-files", "-z",
            "--cached", "--others", "--exclude-standard",
        ])
        if listing.returncode == 0:
            entries = listing.stdout.decode("utf-8", "replace").split("\0")
            return [x for x in entries if x], True

    files = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
        for name in filenames:
            try:
                files.append((Path(dirpath) / name).relative_to(root).as_posix())
            except ValueError:
                pass
    return files, False


def read_text(path, limit=MAX_SCAN_BYTES):
    try:
        with open(path, "rb") as fh:
            head = fh.read(4096)
            if b"\x00" in head:
                return None
            data = head + fh.read(limit)
        return data.decode("utf-8", "replace")
    except OSError:
        return None


def add(findings, severity, code, message):
    findings.append({"severity": severity, "code": code, "message": message})


def is_secret_filename(name):
    lowered = name.lower()
    if lowered in SAFE_ENV:
        return False
    if lowered.startswith(".env"):
        return True
    if lowered in SECRET_FILENAMES:
        return True
    return any(fnmatch.fnmatch(lowered, glob) for glob in SECRET_GLOBS)


def in_build_dir(rel):
    parts = rel.split("/")
    return any(part in BUILD_DIRS for part in parts[:-1])


def check_license(root, files, findings):
    names = {PurePosixPath(f).name.lower() for f in files}
    license_files = names & {"license", "license.md", "license.txt", "copying", "copying.txt"}
    manifest_license = None

    package_json = root / "package.json"
    if package_json.is_file():
        try:
            data = json.loads(package_json.read_text(encoding="utf-8"))
            value = data.get("license")
            if isinstance(value, str):
                manifest_license = value
            elif isinstance(value, dict):
                manifest_license = value.get("type")
        except (OSError, ValueError):
            pass

    if manifest_license is None:
        for manifest, pattern in (
            ("Cargo.toml", r'(?m)^\s*license\s*=\s*"([^"]+)"'),
            ("pyproject.toml", r'(?m)^\s*license\s*=\s*"([^"]+)"'),
        ):
            path = root / manifest
            if path.is_file():
                text = read_text(path, 256 * 1024) or ""
                match = re.search(pattern, text)
                if match:
                    manifest_license = match.group(1)
                    break

    if not license_files and not manifest_license:
        add(findings, "warning", "no-license",
            "没有 LICENSE 文件，package.json、Cargo.toml、pyproject.toml 中也没有 license 字段")
    elif not license_files:
        add(findings, "warning", "no-license-file",
            f"清单声明了 {manifest_license!r}，但没有 LICENSE 文件，GitHub 无法识别")
    elif not manifest_license:
        add(findings, "info", "license-file-only",
            "有 LICENSE 文件；清单文件未声明 license 字段")


def link_target(raw):
    ref = raw.strip()
    if ref.startswith("<") and ref.endswith(">"):
        ref = ref[1:-1]
    if ref.startswith(("http://", "https://", "//", "mailto:", "tel:", "data:", "#")):
        return None
    ref = unquote(ref.split("#")[0].split("?")[0])
    if not ref:
        return None
    return ref.lstrip("/")


def check_readme_links(root, files, findings):
    readme = None
    for candidate in ("README.md", "readme.md", "Readme.md"):
        if candidate in files:
            readme = root / candidate
            break
    if readme is None:
        add(findings, "warning", "no-readme", "仓库根目录没有 README.md")
        return

    text = read_text(readme, 1024 * 1024)
    if text is None:
        return

    missing = 0
    for match in MD_LINK.finditer(text):
        target = link_target(match.group(1))
        if target is None:
            continue
        if not (root / target).exists():
            is_image = match.group(0).startswith("!")
            label = "README 图片缺失" if is_image else "README 链接缺失"
            add(findings, "warning", "broken-readme-link", f"{label}: {target}")
            missing += 1
            if missing >= 15:
                return

    for match in HTML_ATTR.finditer(text):
        target = link_target(match.group(1))
        if target is None:
            continue
        if not (root / target).exists():
            add(findings, "warning", "broken-readme-link", f"README 图片缺失: {target}")
            missing += 1
            if missing >= 15:
                return


def main():
    parser = argparse.ArgumentParser(description="GitHub 项目发布前预检")
    parser.add_argument("--root", default=".", help="要检查的项目根目录")
    parser.add_argument("--strict", action="store_true", help="存在警告时也返回退出码 1")
    parser.add_argument("--json-out", help="把检查结果写入这个 JSON 文件")
    parser.add_argument("--max-file-mb", type=float, default=50.0,
                        help="达到该大小的文件视为阻塞（默认 50 MB）")
    args = parser.parse_args()

    root = Path(args.root).resolve()
    if not root.is_dir():
        print(f"错误：不是目录：{root}")
        return 2

    files, is_git = list_files(root)
    findings = []
    scanned = 0

    if is_git:
        toplevel = run(["git", "-C", str(root), "rev-parse", "--show-toplevel"])
        if toplevel.returncode == 0:
            top_path = toplevel.stdout.decode("utf-8", "replace").strip()
            if top_path and os.path.normcase(os.path.abspath(top_path)) != os.path.normcase(str(root)):
                add(findings, "warning", "nested-git",
                    f"根目录位于 Git 仓库 {top_path} 内部；发布前请暂存一份干净副本")

    if not files:
        add(findings, "warning", "empty-tree", "没有找到可检查的文件")

    for rel in files:
        full = root / rel
        name = PurePosixPath(rel).name

        if not in_build_dir(rel) and is_secret_filename(name):
            add(findings, "blocker", "secret-file",
                f"{rel} 看起来是密钥或凭据文件")

        try:
            size = full.stat().st_size
        except OSError:
            continue
        if size >= args.max_file_mb * 1024 * 1024:
            add(findings, "blocker", "large-file",
                f"{rel} 为 {size / 1024 / 1024:.1f} MB（上限 {args.max_file_mb:.0f} MB）")
        elif size >= 10 * 1024 * 1024:
            add(findings, "warning", "large-file",
                f"{rel} 为 {size / 1024 / 1024:.1f} MB；超过 50 MB 时 GitHub 会警告")

        if in_build_dir(rel):
            continue
        if scanned >= MAX_CONTENT_SCAN:
            add(findings, "warning", "scan-truncated",
                f"内容扫描在 {MAX_CONTENT_SCAN} 个文件后停止")
            break
        if size > MAX_SCAN_BYTES:
            continue

        text = read_text(full)
        if text is None:
            continue
        scanned += 1

        for code, pattern, severity in SECRET_PATTERNS:
            shown = 0
            for match in pattern.finditer(text):
                line = text.count("\n", 0, match.start()) + 1
                add(findings, severity, code,
                    f"{rel}:{line} 命中 {code} 模式")
                shown += 1
                if shown >= 3:
                    break

        shown = 0
        for match in PERSONAL_PATH.finditer(text):
            line = text.count("\n", 0, match.start()) + 1
            add(findings, "warning", "personal-path",
                f"{rel}:{line} 包含个人绝对路径")
            shown += 1
            if shown >= 3:
                break

    for directory in sorted(BUILD_DIRS):
        path = root / directory
        if not path.is_dir():
            continue
        if is_git:
            ignored = run(["git", "-C", str(root), "check-ignore", "-q", directory])
            if ignored.returncode != 0:
                add(findings, "warning", "build-not-ignored",
                    f"{directory}/ 存在，但未被 .gitignore 覆盖")
        else:
            add(findings, "warning", "build-not-ignored",
                f"{directory}/ 存在；发布前确认已排除")

    if not (root / ".gitignore").exists():
        add(findings, "warning", "no-gitignore", "仓库根目录没有 .gitignore")
    if not (root / ".gitattributes").exists():
        add(findings, "info", "no-gitattributes",
            "没有 .gitattributes；建议添加 '* text=auto eol=lf' 以稳定换行符")

    if is_git:
        count = run(["git", "-C", str(root), "rev-list", "--count", "--all"])
        try:
            commits = int(count.stdout.decode("utf-8", "replace").strip() or "0")
        except ValueError:
            commits = 0
        if commits:
            add(findings, "info", "git-history",
                f"检测到 {commits} 个提交；预检只扫描当前目录树，"
                "发布已有历史前请运行 gitleaks 或 trufflehog")

    check_license(root, files, findings)
    check_readme_links(root, files, findings)

    counts = {severity: 0 for severity in SEVERITY_ORDER}
    for finding in findings:
        counts[finding["severity"]] += 1

    print()
    print("publish-github 发布前预检")
    print(f"根目录: {root}")
    print(f"模式: {'Git 索引' if is_git else '目录遍历'}")
    print(f"考虑文件数: {len(files)}   已扫描内容: {scanned}")
    print()

    for severity in SEVERITY_ORDER:
        group = [f for f in findings if f["severity"] == severity]
        if not group:
            continue
        print(f"{SEVERITY_LABELS[severity]} ({len(group)})")
        for finding in group:
            print(f"  [{finding['code']}] {finding['message']}")
        print()

    print(f"汇总: {counts['blocker']} 个阻塞，{counts['warning']} 个警告，{counts['info']} 个提示")

    if counts["blocker"]:
        print("结果: 已阻塞 - 发布前必须修复阻塞项")
        exit_code = 2
    elif args.strict and counts["warning"]:
        print("结果: 存在警告（严格模式）")
        exit_code = 1
    else:
        print("结果: 通过")
        exit_code = 0

    if args.json_out:
        payload = {
            "root": str(root),
            "mode": "git-index" if is_git else "directory-walk",
            "files_considered": len(files),
            "files_scanned": scanned,
            "counts": counts,
            "findings": findings,
            "exit_code": exit_code,
        }
        Path(args.json_out).write_text(
            json.dumps(payload, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"JSON: {Path(args.json_out).resolve()}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
