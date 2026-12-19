"""目录树渲染：只把 Node 转成字符串，不访问文件系统。"""

from __future__ import annotations

from .scanner import Node

_SIZE_UNITS: tuple[str, ...] = ("KB", "MB", "GB")
_RESET = "\033[0m"
_DIRECTORY_STYLE = "\033[1;34m"


def format_size(size: int) -> str:
    """把字节数转成 B/KB/MB/GB 文本（1024 进制，最多保留一位小数）。"""
    if size < 0:
        raise ValueError("size 不能为负数")
    if size < 1024:
        return f"{size} B"

    value = size / 1024
    unit_index = 0
    while value >= 1024 and unit_index < len(_SIZE_UNITS) - 1:
        value /= 1024
        unit_index += 1

    rounded = round(value, 1)
    # 例如 1 GB - 1 B 会四舍五入成 1024.0 MB，此时进位为 1 GB。
    if rounded >= 1024 and unit_index < len(_SIZE_UNITS) - 1:
        rounded /= 1024
        unit_index += 1

    number = f"{rounded:.1f}".rstrip("0").rstrip(".")
    return f"{number} {_SIZE_UNITS[unit_index]}"


def _format_name(node: Node, color: bool) -> str:
    """给目录名补上斜杠，并按需包裹目录颜色。"""
    name = node.name
    if node.is_dir and not name.endswith(("/", "\\")):
        name += "/"
    if node.is_dir and color:
        return f"{_DIRECTORY_STYLE}{name}{_RESET}"
    return name


def format_tree(
    node: Node,
    *,
    show_size: bool = False,
    color: bool = True,
) -> str:
    """把节点树渲染成多行文本；返回值末尾不带换行符。"""
    lines: list[str] = []

    def visit(current: Node, prefix: str, is_last: bool | None) -> None:
        if is_last is None:
            connector = ""
            child_prefix = prefix
        else:
            connector = "└── " if is_last else "├── "
            child_prefix = prefix + ("    " if is_last else "│   ")

        line = prefix + connector + _format_name(current, color)
        if show_size and not current.is_dir:
            line += f" ({format_size(current.size)})"
        lines.append(line)

        last_index = len(current.children) - 1
        for index, child in enumerate(current.children):
            visit(child, child_prefix, index == last_index)

    visit(node, "", None)
    return "\n".join(lines)
