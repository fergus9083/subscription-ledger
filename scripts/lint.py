#!/usr/bin/env python3
"""零依赖的轻量检查器：风格、未用导入、脱敏扫描与文档口吻检查。"""

from __future__ import annotations

import ast
import re
import sys
from pathlib import Path

MAX_LINE = 100
ROOT = Path(__file__).resolve().parents[1]
SOURCE_DIRS = ("src", "tests", "scripts")
TEXT_SUFFIXES = frozenset({".py", ".md", ".toml", ".yml", ".yaml", ".json", ".csv"})
TEXT_NAMES = frozenset({".gitignore"})


def _join(*parts: str) -> str:
    """拼字符串，避免检查器自己的源码被正则命中。"""
    return "".join(parts)


PRIVACY_PATTERNS = {
    "凭证形状": re.compile(_join("gh", "[pousr]_[A-Za-z0-9]{36}")),
    "私钥头": re.compile(_join("-----BEGIN ", "(RSA |OPENSSH |EC |DSA )?", "PRIVATE KEY-----")),
    "AWS 密钥形状": re.compile(_join("AKIA", "[0-9A-Z]{16}")),
    "Bearer 令牌": re.compile(_join("Bearer ", "[A-Za-z0-9._-]{16,}")),
    "主机绝对路径": re.compile(_join("/", "(Users|home|var/www|etc|private/var)/")),
    "内网 IP": re.compile(
        _join(r"\b(?:10|172\.(?:1[6-9]|2\d|3[01])|192\.168)\.", r"\d{1,3}\.\d{1,3}\b")
    ),
    "内网域名后缀": re.compile(_join(r"\.(internal|local|lan|corp)\b")),
    "外部地址": re.compile(_join(r"https?://", r"[A-Za-z0-9.-]+")),
}

BANNED_PHRASES = tuple(
    re.compile(re.escape(phrase))
    for phrase in (
        _join("数据", "不足，不臆造"),
        _join("本轮", "未重跑"),
        _join("公开账号", "现状照录"),
        _join("可核验", "内容"),
        _join("置顶", "位"),
        _join("L2", "审批"),
        _join("简历可写", "的一行"),
        _join("选型", "依据"),
        _join("Deterministic,", " offline-testable"),
        _join("no tokens,", " no telemetry, no private data"),
        _join("## ", "解决什么"),
        _join("## ", "谁会用"),
        _join("## ", "一条命令跑起来"),
        _join("## ", "验证方式"),
        _join("## ", "License"),
    )
)

SELF_SAMPLES = (
    ("凭证形状", _join("gh", "p_", "a" * 36)),
    ("私钥头", _join("-----BEGIN ", "RSA ", "PRIVATE KEY-----")),
    ("AWS 密钥形状", _join("AKIA", "A" * 16)),
    ("Bearer 令牌", _join("Bearer ", "A" * 20)),
    ("主机绝对路径", _join("/", "Users", "/", "someone/project")),
    ("内网 IP", _join("192.", "168.1.10")),
    ("内网域名后缀", _join("some-host", ".", "internal")),
    ("外部地址", _join("http", "://example.invalid")),
)


def self_test() -> list[str]:
    errors: list[str] = []
    for label, sample in SELF_SAMPLES:
        if not PRIVACY_PATTERNS[label].search(sample):
            errors.append(f"自检失败：{label} 的正则没抓到合成样例")
    for pattern in BANNED_PHRASES:
        phrase = pattern.pattern
        if not re.search(re.escape(phrase), phrase):
            errors.append("自检失败：口吻检查没生效")
    return errors


def imported_names(tree: ast.AST) -> dict[str, int]:
    names: dict[str, int] = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                names[alias.asname or alias.name.split(".")[0]] = node.lineno
        elif isinstance(node, ast.ImportFrom):
            if node.module == "__future__":
                continue
            for alias in node.names:
                if alias.name != "*":
                    names[alias.asname or alias.name] = node.lineno
    return names


def check_python(rel: Path, text: str, tree: ast.AST) -> list[str]:
    errors: list[str] = []
    lines = text.splitlines()
    for lineno, line in enumerate(lines, start=1):
        if len(line) > MAX_LINE:
            errors.append(f"{rel}:{lineno}: 行宽 {len(line)} > {MAX_LINE}")
        if "\t" in line:
            errors.append(f"{rel}:{lineno}: 含制表符")
    if rel.name not in ("__init__.py", "__main__.py"):
        used = {node.id for node in ast.walk(tree) if isinstance(node, ast.Name)}
        used |= {node.attr for node in ast.walk(tree) if isinstance(node, ast.Attribute)}
        for name, lineno in imported_names(tree).items():
            if name not in used and name not in text.split("__all__", 1)[-1]:
                errors.append(f"{rel}:{lineno}: 未使用的导入 {name}")
    for node in ast.walk(tree):
        if isinstance(node, ast.Call) and isinstance(node.func, ast.Name):
            if node.func.id in ("eval", "exec"):
                errors.append(f"{rel}:{node.lineno}: 禁止使用 {node.func.id}()")
    return errors


def check_file(path: Path) -> list[str]:
    rel = path.relative_to(ROOT)
    text = path.read_text(encoding="utf-8")
    errors: list[str] = []
    tree = None
    if rel.suffix == ".py":
        try:
            tree = ast.parse(text, filename=str(rel))
        except SyntaxError as exc:
            return [f"{rel}:{exc.lineno}: 语法错误: {exc.msg}"]

    for lineno, line in enumerate(text.splitlines(), start=1):
        if line.rstrip() != line:
            errors.append(f"{rel}:{lineno}: 行尾空白")
        for label, pattern in PRIVACY_PATTERNS.items():
            if pattern.search(line):
                errors.append(f"{rel}:{lineno}: 命中{label}（不回显内容）")
                break
        if rel.suffix == ".md":
            for pattern in BANNED_PHRASES:
                if pattern.search(line):
                    errors.append(f"{rel}:{lineno}: 命中模板腔措辞（不回显内容）")
                    break
    if text and not text.endswith("\n"):
        errors.append(f"{rel}: 缺少末尾换行")
    if tree is not None:
        errors.extend(check_python(rel, text, tree))
    return errors


def iter_text_files() -> list[Path]:
    files: list[Path] = []
    for path in sorted(ROOT.rglob("*")):
        if any(part in (".git", "__pycache__", ".venv", "build", "dist") for part in path.parts):
            continue
        if not path.is_file():
            continue
        if path.suffix in TEXT_SUFFIXES or path.name in TEXT_NAMES:
            files.append(path)
    return files


def main() -> int:
    errors = self_test()
    found = 0
    for path in iter_text_files():
        errors.extend(check_file(path))
        found += 1
    if errors:
        for item in errors:
            print("lint:", item, file=sys.stderr)
        print(f"lint: 失败（{len(errors)} 项）", file=sys.stderr)
        return 1
    print(f"lint: 干净（检查 {found} 个文本文件，脱敏与口吻自检通过）")
    return 0


if __name__ == "__main__":
    sys.exit(main())
