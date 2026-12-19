"""dirviz 命令行入口：解析参数，调用 scanner 和 formatter，并输出结果。"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from typing import NoReturn

from .formatter import format_tree
from .scanner import (
    NotDirectoryError,
    PathNotFoundError,
    ScanReport,
    scan_directory_with_report,
)


class _ArgumentParser(argparse.ArgumentParser):
    """把 argparse 的常见英文报错改成简洁的中文。"""

    def error(self, message: str) -> NoReturn:
        self.print_usage(sys.stderr)
        self.exit(2, f"错误：{_translate_error(message)}\n")


def _translate_error(message: str) -> str:
    """翻译 argparse 生成的常见错误；未识别的消息保持原样。"""
    replacements = (
        ("the following arguments are required: ", "缺少必需参数："),
        ("unrecognized arguments: ", "无法识别的参数："),
        ("ambiguous option: ", "选项不明确："),
    )
    for prefix, chinese in replacements:
        if message.startswith(prefix):
            return chinese + message[len(prefix):]

    prefix = "argument "
    if message.startswith(prefix):
        argument, separator, detail = message[len(prefix):].partition(": ")
        if separator:
            if detail == "expected one argument":
                detail = "缺少参数值"
            return f"参数 {argument}：{detail}"
    return message


def _non_negative_int(value: str) -> int:
    """argparse 类型转换器：只接受非负整数。"""
    try:
        number = int(value)
    except ValueError:
        raise argparse.ArgumentTypeError(
            f"必须是非负整数，收到：{value!r}"
        ) from None
    if number < 0:
        raise argparse.ArgumentTypeError(f"必须是非负整数，收到：{value!r}")
    return number


def build_parser() -> argparse.ArgumentParser:
    """构建命令行解析器。"""
    parser = _ArgumentParser(
        prog="dirviz",
        usage=(
            "%(prog)s <path> [--depth N] [--filter PATTERN] "
            "[--size] [--no-color]"
        ),
        description="以树状结构显示目录内容；目录排在文件前，同类按名称排序。",
        epilog='示例：dirviz . --depth 2 --filter "*.py" --size --no-color',
        allow_abbrev=False,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument("path", metavar="<path>", help="要显示的目录路径")
    parser.add_argument(
        "--depth",
        type=_non_negative_int,
        default=3,
        metavar="N",
        help="显示层数，默认 3；0 表示只显示根目录",
    )
    parser.add_argument(
        "--filter",
        dest="pattern",
        metavar="PATTERN",
        help='只显示文件名匹配 PATTERN 的文件（如 "*.py"）；目录始终显示',
    )
    parser.add_argument(
        "--size",
        action="store_true",
        help="在每个文件后显示大小",
    )
    parser.add_argument(
        "--no-color",
        action="store_true",
        help="关闭 ANSI 彩色输出，便于重定向和管道",
    )
    return parser


def _print_error(message: str) -> None:
    """以统一的中文格式把错误写到标准错误。"""
    print(f"错误：{message}", file=sys.stderr)


def _scan_for_cli(
    path: str,
    *,
    depth: int = 3,
    pattern: str | None = None,
) -> ScanReport | None:
    """扫描目录并把异常转成中文错误；失败时返回 None。"""
    try:
        return scan_directory_with_report(
            path, depth=depth, pattern=pattern
        )
    except PathNotFoundError:
        _print_error(f"路径不存在：{path}")
    except NotDirectoryError:
        _print_error(f"不是目录：{path}")
    except OSError as error:
        detail = error.strerror or str(error)
        _print_error(f"读取目录失败：{path}（{detail}）")
    return None


def _print_report(
    report: ScanReport,
    *,
    show_size: bool = False,
    color: bool = True,
) -> None:
    """打印目录树，并在必要时向 stderr 提示跳过的目录。"""
    print(
        format_tree(report.root, show_size=show_size, color=color)
    )
    if report.skipped_dirs > 0:
        # 先刷新标准输出，确保重定向时这条提示仍出现在目录树之后。
        sys.stdout.flush()
        print(
            f"警告：跳过 {report.skipped_dirs} 个无权限目录",
            file=sys.stderr,
        )


def _is_interactive_terminal() -> bool:
    """判断标准输入和标准输出是否都连接到真实终端。"""
    try:
        return sys.stdin.isatty() and sys.stdout.isatty()
    except (AttributeError, OSError, ValueError):
        return False


def _should_run_interactive(argv: Sequence[str] | None) -> bool:
    """仅在无参数且连接真实终端时启用交互模式。"""
    arguments = sys.argv[1:] if argv is None else argv
    return len(arguments) == 0 and _is_interactive_terminal()


def _clean_interactive_path(raw: str) -> str:
    """清理拖入路径的空白和成对引号；空输入代表当前目录。"""
    value = raw.strip()
    if (
        len(value) >= 2
        and value[0] == value[-1]
        and value[0] in {'"', "'"}
    ):
        value = value[1:-1].strip()
    return value or "."


def _run_interactive() -> int:
    """无参数终端模式：询问目录、展示目录树，并等待回车退出。"""
    print("dirviz 目录树查看器（交互模式）")
    print("把文件夹拖进窗口，或输入目录路径后按回车。")
    print("直接按回车查看当前目录；输入 q 退出。")
    print("默认显示 3 层，目录为蓝色，文件不显示大小。\n")

    try:
        while True:
            try:
                raw_path = input("目录（回车=当前目录，q=退出）：")
            except EOFError:
                print("\n未读取到输入，已退出。", file=sys.stderr)
                return 1

            command = raw_path.strip().casefold()
            if command in {"q", "quit", "exit", "退出"}:
                return 0

            path = _clean_interactive_path(raw_path)
            report = _scan_for_cli(path)
            if report is None:
                continue

            print()
            _print_report(report)
            print()
            try:
                input("按回车键退出...")
            except EOFError:
                return 0
            return 0
    except KeyboardInterrupt:
        print("\n已取消。", file=sys.stderr)
        return 130


def main(argv: Sequence[str] | None = None) -> int:
    """程序入口：返回退出码；无参数时在真实终端进入交互模式。"""
    if _should_run_interactive(argv):
        return _run_interactive()

    parser = build_parser()
    args = parser.parse_args(argv)

    report = _scan_for_cli(
        args.path, depth=args.depth, pattern=args.pattern
    )
    if report is None:
        return 1

    _print_report(
        report, show_size=args.size, color=not args.no_color
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
