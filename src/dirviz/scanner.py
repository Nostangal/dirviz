"""目录扫描：读取文件系统并返回 Node，本模块不打印任何内容。"""

from __future__ import annotations

import fnmatch
import os
import stat
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Node:
    """目录树节点。

    size 仅对文件有意义（单位为字节），目录固定为 0。
    children 仅对目录有意义，文件为空列表。
    """

    name: str
    is_dir: bool
    size: int = 0
    children: list[Node] = field(default_factory=list)


@dataclass
class ScanReport:
    """一次扫描的完整结果：目录树，以及跳过的无权限目录数。"""

    root: Node
    skipped_dirs: int = 0


class ScanError(Exception):
    """扫描相关错误的基类。"""


class PathNotFoundError(ScanError):
    """目标路径不存在。"""


class NotDirectoryError(ScanError):
    """目标路径存在，但不是目录。"""


def scan_directory(
    path: str | os.PathLike[str],
    *,
    depth: int = 3,
    pattern: str | None = None,
) -> Node:
    """扫描目录并返回根节点。

    depth 表示根目录以下最多显示的层数：0 只返回根目录，1 返回直接子项，
    依此类推。pattern 只按文件名过滤文件，目录始终保留。
    若还要读取跳过目录数，请使用 scan_directory_with_report()。
    """
    return scan_directory_with_report(
        path, depth=depth, pattern=pattern
    ).root


def scan_directory_with_report(
    path: str | os.PathLike[str],
    *,
    depth: int = 3,
    pattern: str | None = None,
) -> ScanReport:
    """扫描目录，并报告跳过的无权限目录数。

    depth 和 pattern 的含义与 scan_directory() 相同。无权限目录不会中断扫描；
    每跳过一个目录，报告的 skipped_dirs 就增加 1。
    """
    if depth < 0:
        raise ValueError("depth 不能为负数")

    root = Path(path)
    root_name = _root_name(root)
    try:
        mode = root.stat().st_mode
    except (FileNotFoundError, NotADirectoryError):
        raise PathNotFoundError(str(path)) from None
    except PermissionError:
        return ScanReport(Node(name=root_name, is_dir=True), skipped_dirs=1)

    if not stat.S_ISDIR(mode):
        raise NotDirectoryError(str(path))

    return _scan_dir(root, root_name, depth, pattern)


def _root_name(path: Path) -> str:
    """返回根节点显示名；相对路径先转成绝对路径，盘符根保留完整路径。"""
    absolute = Path(os.path.abspath(os.fspath(path)))
    return absolute.name or str(absolute)


def _scan_dir(
    directory: Path, name: str, depth: int, pattern: str | None
) -> ScanReport:
    """递归读取一个目录；depth 是当前目录之下还能展开的层数。"""
    node = Node(name=name, is_dir=True)
    if depth == 0:
        return ScanReport(node)

    try:
        with os.scandir(directory) as iterator:
            entries = list(iterator)
    except PermissionError:
        return ScanReport(node, skipped_dirs=1)

    skipped_dirs = 0
    for entry in entries:
        try:
            is_dir = entry.is_dir(follow_symlinks=False)
        except OSError:
            continue

        if is_dir:
            child_report = _scan_dir(
                Path(entry.path), entry.name, depth - 1, pattern
            )
            node.children.append(child_report.root)
            skipped_dirs += child_report.skipped_dirs
            continue

        # 符号链接不跟随，按普通文件项处理，避免目录链接造成循环。
        if pattern is not None and not fnmatch.fnmatchcase(
            entry.name, pattern
        ):
            continue

        try:
            size = entry.stat(follow_symlinks=False).st_size
        except OSError:
            continue
        node.children.append(Node(name=entry.name, is_dir=False, size=size))

    node.children.sort(
        key=lambda child: (not child.is_dir, child.name.casefold(), child.name)
    )
    return ScanReport(node, skipped_dirs)
