#!/usr/bin/env python3
"""发布后核验 GitHub 仓库和 Release。

检查仓库可见性与许可证识别、提交作者、标签对齐、Release 附件（大小和 SHA256）、
README 图片可用性，以及本地发布副本中的跟踪文件。

有任何检查失败时退出码为 1。
"""

from __future__ import annotations

import argparse
import base64
import hashlib
import json
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import time
import unicodedata
import urllib.error
import urllib.request
from pathlib import Path
from urllib.parse import quote, unquote

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

BUILD_DIRS = {
    "node_modules", "target", "dist", "build", "out", ".next", ".nuxt",
    ".svelte-kit", ".venv", "venv", "__pycache__", "coverage", "htmlcov",
    "Pods", "DerivedData", ".gradle", ".turbo", ".parcel-cache",
}
SECRET_NAMES = {
    ".env", ".env.local", ".env.production", ".env.development",
    "credentials.json", "service-account.json", ".netrc",
    "id_rsa", "id_dsa", "id_ecdsa", "id_ed25519",
}
MD_IMG = re.compile(r"!\[[^\]]*\]\(([^)\s]+)")
HTML_IMG = re.compile(r"<img\b[^>]*\bsrc=[\"']([^\"']+)[\"']", re.IGNORECASE)
NON_RETRY = ("HTTP 404", "HTTP 401", "HTTP 403", "HTTP 422", "not logged",
             "authentication", "Could not resolve to a Repository")

STATUS_LABELS = {"PASS": "通过", "WARN": "警告", "FAIL": "失败", "INFO": "提示"}


def display_width(text):
    """按终端显示宽度计算字符串长度，中文等全角字符算 2 列。"""
    width = 0
    for char in text:
        width += 2 if unicodedata.east_asian_width(char) in ("W", "F") else 1
    return width


def pad(text, width):
    return text + " " * max(0, width - display_width(text))


def run_capture(cmd, timeout=120):
    return subprocess.run(
        cmd, capture_output=True, text=True,
        encoding="utf-8", errors="replace", timeout=timeout,
    )


def run_gh(args, timeout=120, retries=3):
    last = ""
    for attempt in range(retries):
        try:
            proc = run_capture(["gh", *args], timeout)
        except subprocess.TimeoutExpired:
            last = f"超时（{timeout} 秒）"
        else:
            if proc.returncode == 0:
                return proc.stdout.strip()
            last = (proc.stderr or proc.stdout).strip()
            if any(marker in last for marker in NON_RETRY):
                break
        if attempt < retries - 1:
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(last or "gh 命令执行失败")


def gh_json(path):
    output = run_gh(["api", path])
    return json.loads(output) if output else None


def sha256_file(path):
    digest = hashlib.sha256()
    with open(path, "rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def add(checks, status, name, detail=""):
    checks.append({"status": status, "name": name, "detail": str(detail)})


def is_secret_name(name):
    lowered = name.lower()
    if lowered in {".env.example", ".env.sample", ".env.template", ".env.dist"}:
        return False
    return lowered in SECRET_NAMES or lowered.startswith(".env") or lowered.endswith(
        (".pem", ".key", ".p12", ".pfx", ".jks", ".keystore")
    )


def check_images(checks, repo, ref, visibility, readme_meta):
    content = base64.b64decode(readme_meta.get("content", "")).decode("utf-8", "replace")
    readme_path = readme_meta.get("path", "README.md")
    base = posixpath.dirname(readme_path)

    refs = []
    for pattern in (MD_IMG, HTML_IMG):
        for match in pattern.finditer(content):
            value = match.group(1).strip()
            if value not in refs:
                refs.append(value)

    local_refs = []
    for value in refs:
        if value.startswith(("http://", "https://", "//", "data:", "#", "mailto:")):
            continue
        clean = unquote(value.split("#")[0].split("?")[0])
        if not clean:
            continue
        if clean.startswith("/"):
            full = clean.lstrip("/")
        else:
            full = posixpath.normpath(posixpath.join(base, clean))
        if full.startswith("../"):
            add(checks, "FAIL", "README 图片", f"{value} 超出了仓库根目录")
            continue
        local_refs.append(full)

    if not local_refs:
        add(checks, "INFO", "README 图片", "没有引用本地图片")
        return

    for full in local_refs[:20]:
        try:
            if visibility == "public":
                url = (
                    "https://raw.githubusercontent.com/"
                    f"{repo}/{quote(ref, safe='')}/{quote(full, safe='/')}"
                )
                request = urllib.request.Request(
                    url, method="HEAD",
                    headers={"User-Agent": "publish-github-skill"},
                )
                status_code = 0
                content_type = ""
                for attempt in range(3):
                    try:
                        with urllib.request.urlopen(request, timeout=30) as response:
                            status_code = response.status
                            content_type = response.headers.get_content_type()
                        break
                    except (urllib.error.URLError, TimeoutError):
                        if attempt == 2:
                            raise
                        time.sleep(2 * (attempt + 1))
                if status_code == 200 and content_type.startswith("image/"):
                    add(checks, "PASS", "README 图片", f"{full}（{content_type}）")
                else:
                    add(checks, "FAIL", "README 图片",
                        f"{full} 返回 {status_code} {content_type or '未知类型'}")
            else:
                meta = gh_json(f"repos/{repo}/contents/{quote(full, safe='/')}?ref={quote(ref, safe='')}")
                size = meta.get("size", 0) if isinstance(meta, dict) else 0
                if size > 0:
                    add(checks, "PASS", "README 图片", f"{full}（{size} 字节）")
                else:
                    add(checks, "FAIL", "README 图片", f"{full} 缺失或为空")
        except Exception as exc:  # noqa: BLE001 - 任何传输错误都要记录
            add(checks, "FAIL", "README 图片", f"{full}: {exc}")


def check_local_copy(checks, root, ref, remote_sha, tag, remote_tag_sha):
    tracked_output = run_capture(["git", "-C", root, "ls-files"]).stdout
    tracked = [line for line in tracked_output.splitlines() if line]

    bad_secrets = []
    bad_build = []
    for rel in tracked:
        name = rel.rsplit("/", 1)[-1]
        if is_secret_name(name):
            bad_secrets.append(rel)
        parts = rel.split("/")
        if any(part in BUILD_DIRS for part in parts[:-1]):
            bad_build.append(rel)

    if bad_secrets:
        add(checks, "FAIL", "跟踪文件", f"跟踪了密钥文件: {', '.join(bad_secrets[:5])}")
    elif bad_build:
        add(checks, "WARN", "跟踪文件", f"跟踪了构建产物: {', '.join(bad_build[:5])}")
    else:
        add(checks, "PASS", "跟踪文件", f"{len(tracked)} 个文件，没有构建产物或凭据")

    head = run_capture(["git", "-C", root, "rev-parse", "HEAD"]).stdout.strip()
    if head and remote_sha and head != remote_sha:
        add(checks, "WARN", "本地 HEAD", f"{head[:7]} 与 {ref} {remote_sha[:7]} 不一致")
    elif head:
        add(checks, "PASS", "本地 HEAD", f"{head[:7]} 与 {ref} 一致")

    dirty = run_capture(["git", "-C", root, "status", "--porcelain"]).stdout.strip()
    add(checks, "WARN" if dirty else "PASS", "工作区",
        "有未提交改动" if dirty else "干净")

    local_tag = run_capture(
        ["git", "-C", root, "rev-parse", f"{tag}^{{commit}}"]
    )
    if local_tag.returncode != 0:
        add(checks, "WARN", "本地标签", f"{tag} 在本地副本中不存在")
    else:
        local_tag_sha = local_tag.stdout.strip()
        if remote_tag_sha and local_tag_sha != remote_tag_sha:
            add(checks, "FAIL", "本地标签",
                f"{tag} 本地为 {local_tag_sha[:7]}，远端为 {remote_tag_sha[:7]}")
        else:
            add(checks, "PASS", "本地标签", f"{tag} -> {local_tag_sha[:7]}")


def main():
    parser = argparse.ArgumentParser(description="核验 GitHub 仓库和 Release")
    parser.add_argument("--repo", required=True, help="owner/name")
    parser.add_argument("--tag", required=True, help="Release 标签")
    parser.add_argument("--ref", default="main", help="发布分支")
    parser.add_argument("--expect-license", help="期望的 SPDX 标识，例如 MIT")
    parser.add_argument("--expect-visibility", default="public", choices=["public", "private"],
                        help="期望的仓库可见性")
    parser.add_argument("--asset", action="append", default=[],
                        help="需要比对的本地 Release 附件；可重复")
    parser.add_argument("--root", help="本地发布副本，用于检查标签和跟踪文件")
    parser.add_argument("--require-tag-at-ref", action="store_true",
                        help="标签未指向 --ref 时判定失败")
    parser.add_argument("--skip-download", action="store_true",
                        help="API 没有 digest 时不要下载附件")
    parser.add_argument("--json-out", help="把结果写入这个 JSON 文件")
    args = parser.parse_args()

    checks = []
    if shutil.which("gh") is None:
        print("错误：未安装 GitHub CLI（gh），或它不在 PATH 中")
        return 1

    try:
        info = gh_json(f"repos/{args.repo}")
    except Exception as exc:  # noqa: BLE001
        print(f"错误：无法读取仓库 {args.repo}：{exc}")
        return 1

    visibility = info.get("visibility") or ("private" if info.get("private") else "public")
    add(checks, "PASS" if visibility == args.expect_visibility else "FAIL",
        "仓库可见性", f"{visibility}（期望 {args.expect_visibility}）")

    license_info = info.get("license") or {}
    spdx = license_info.get("spdx_id")
    if args.expect_license:
        add(checks, "PASS" if spdx == args.expect_license else "FAIL",
            "许可证", f"{spdx or '无'}（期望 {args.expect_license}）")
    else:
        add(checks, "PASS" if spdx and spdx != "NOASSERTION" else "WARN",
            "许可证", spdx or "未识别")

    add(checks, "PASS" if info.get("description") else "WARN",
        "仓库描述", info.get("description") or "空")
    topics = info.get("topics") or []
    add(checks, "PASS" if topics else "WARN", "Topics", f"已配置 {len(topics)} 个")

    if info.get("default_branch") and info["default_branch"] != args.ref:
        add(checks, "WARN", "默认分支",
            f"{info['default_branch']}（当前检查 {args.ref}）")

    commit = None
    remote_sha = None
    try:
        commit = gh_json(f"repos/{args.repo}/commits/{quote(args.ref, safe='')}")
        remote_sha = commit.get("sha")
        author = (commit.get("author") or {}).get("login")
        if author:
            add(checks, "PASS", "提交作者", f"{author}，提交 {remote_sha[:7]}")
        else:
            add(checks, "WARN", "提交作者",
                f"提交邮箱未关联 GitHub 账号（{remote_sha[:7]}）")
    except Exception as exc:  # noqa: BLE001
        add(checks, "FAIL", "提交", str(exc))

    remote_tag_sha = None
    try:
        tag_commit = gh_json(f"repos/{args.repo}/commits/{quote(args.tag, safe='')}")
        remote_tag_sha = tag_commit.get("sha")
        if remote_tag_sha and remote_sha:
            same = remote_tag_sha == remote_sha
            status = "PASS" if same else ("FAIL" if args.require_tag_at_ref else "WARN")
            add(checks, status, "标签对齐",
                f"{args.tag} -> {remote_tag_sha[:7]}，{args.ref} -> {remote_sha[:7]}")
    except Exception as exc:  # noqa: BLE001
        add(checks, "FAIL", "标签", str(exc))

    release = None
    try:
        release = gh_json(f"repos/{args.repo}/releases/tags/{quote(args.tag, safe='')}")
        add(checks, "PASS", "Release", release.get("html_url", ""))
    except Exception as exc:  # noqa: BLE001
        add(checks, "FAIL", "Release", str(exc))

    assets_by_name = {}
    if release:
        assets_by_name = {asset.get("name"): asset for asset in release.get("assets", [])}

    for local_asset in args.asset:
        path = Path(local_asset)
        if not path.is_file():
            add(checks, "FAIL", "附件", f"本地文件不存在：{local_asset}")
            continue
        name = path.name
        remote_asset = assets_by_name.get(name)
        if not remote_asset:
            add(checks, "FAIL", "附件", f"{name} 没有附加到 {args.tag}")
            continue
        local_size = path.stat().st_size
        remote_size = remote_asset.get("size")
        if remote_size != local_size:
            add(checks, "FAIL", "附件大小",
                f"{name}：本地 {local_size} 字节，远端 {remote_size} 字节")
            continue
        if remote_asset.get("state") != "uploaded":
            add(checks, "FAIL", "附件状态",
                f"{name}：{remote_asset.get('state')}")
            continue

        local_hash = sha256_file(path)
        digest = (remote_asset.get("digest") or "").lower()
        if digest.startswith("sha256:"):
            remote_hash = digest.split(":", 1)[1]
            add(checks, "PASS" if local_hash == remote_hash else "FAIL",
                "附件 SHA256",
                f"{name}：{'一致' if local_hash == remote_hash else '不一致'}")
        elif args.skip_download:
            add(checks, "WARN", "附件 SHA256",
                f"{name}：API 没有 digest，且已跳过下载")
        else:
            with tempfile.TemporaryDirectory(prefix="publish-gh-") as tmp:
                try:
                    run_gh([
                        "release", "download", args.tag,
                        "--repo", args.repo,
                        "--pattern", name,
                        "--dir", tmp,
                        "--clobber",
                    ], timeout=300)
                    downloaded = Path(tmp) / name
                    if not downloaded.is_file():
                        files = [p for p in Path(tmp).iterdir() if p.is_file()]
                        if not files:
                            raise RuntimeError("下载后没有生成文件")
                        downloaded = files[0]
                    remote_hash = sha256_file(downloaded)
                    add(checks, "PASS" if local_hash == remote_hash else "FAIL",
                        "附件 SHA256",
                        f"{name}：{'一致' if local_hash == remote_hash else '不一致'}")
                except Exception as exc:  # noqa: BLE001
                    add(checks, "FAIL", "附件 SHA256", f"{name}: {exc}")

    try:
        readme_meta = gh_json(f"repos/{args.repo}/readme")
        check_images(checks, args.repo, args.ref, visibility, readme_meta)
    except Exception as exc:  # noqa: BLE001
        add(checks, "FAIL", "README", str(exc))

    if args.root:
        check_local_copy(
            checks, args.root, args.ref,
            remote_sha, args.tag, remote_tag_sha,
        )

    counts = {"PASS": 0, "WARN": 0, "FAIL": 0, "INFO": 0}
    for check in checks:
        counts[check["status"]] += 1

    print()
    print("publish-github 发布后核验")
    print(f"仓库: {args.repo}   标签: {args.tag}   分支: {args.ref}")
    print()
    for check in checks:
        status = pad(STATUS_LABELS[check["status"]], 4)
        print(f"{status}  {pad(check['name'], 24)}  {check['detail']}")
    print()
    print(f"汇总: {counts['PASS']} 项通过，{counts['WARN']} 项警告，"
          f"{counts['FAIL']} 项失败，{counts['INFO']} 项提示")

    exit_code = 1 if counts["FAIL"] else 0
    print("结果: " + ("通过" if exit_code == 0 else "需要处理"))

    if args.json_out:
        Path(args.json_out).write_text(
            json.dumps({
                "repo": args.repo,
                "tag": args.tag,
                "ref": args.ref,
                "counts": counts,
                "checks": checks,
                "exit_code": exit_code,
            }, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        print(f"JSON: {Path(args.json_out).resolve()}")

    return exit_code


if __name__ == "__main__":
    sys.exit(main())
