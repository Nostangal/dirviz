from __future__ import annotations

import os
from collections.abc import Iterator
from pathlib import Path

import pytest

from dirviz import cli, scanner
from dirviz.scanner import (
    Node,
    NotDirectoryError,
    PathNotFoundError,
    scan_directory,
    scan_directory_with_report,
)


@pytest.fixture
def tree(tmp_path: Path) -> Path:
    """构造一棵跨过默认三层、同时含目录与多类文件的临时目录树。"""
    root = tmp_path / "root"
    (root / "docs").mkdir(parents=True)
    (root / "src" / "nested" / "deeper").mkdir(parents=True)
    (root / "src" / "main.py").write_bytes(b"x" * 1536)
    (root / "src" / "nested" / "deep.py").write_bytes(b"x" * 10)
    (root / "src" / "nested" / "deeper" / "leaf.txt").write_bytes(b"x" * 7)
    (root / "docs" / "notes.txt").write_bytes(b"notes")
    (root / "README.md").write_bytes(b"readme")
    return root


def _names(node: Node) -> list[str]:
    return [child.name for child in node.children]


def test_scan_builds_sorted_typed_tree_with_sizes(
    tmp_path: Path, tree: Path
) -> None:
    root = scan_directory(tree)

    assert root == Node(
        name="root",
        is_dir=True,
        children=[
            Node(
                name="docs",
                is_dir=True,
                children=[Node(name="notes.txt", is_dir=False, size=5)],
            ),
            Node(
                name="src",
                is_dir=True,
                children=[
                    Node(
                        name="nested",
                        is_dir=True,
                        children=[
                            Node(name="deeper", is_dir=True),
                            Node(name="deep.py", is_dir=False, size=10),
                        ],
                    ),
                    Node(name="main.py", is_dir=False, size=1536),
                ],
            ),
            Node(name="README.md", is_dir=False, size=6),
        ],
    )
    assert scan_directory(tmp_path / "root").name == "root"
    assert all(child.is_dir for child in root.children[:2])


def test_default_depth_is_three(tree: Path) -> None:
    root = scan_directory(tree)
    nested = root.children[1].children[0]

    assert _names(nested) == ["deeper", "deep.py"]
    assert nested.children[0].children == []


def test_depth_zero_returns_root_only(tree: Path) -> None:
    root = scan_directory(tree, depth=0)

    assert root.name == "root"
    assert root.is_dir is True
    assert root.children == []


def test_depth_one_returns_direct_children_without_expanding_dirs(
    tree: Path,
) -> None:
    root = scan_directory(tree, depth=1)

    assert _names(root) == ["docs", "src", "README.md"]
    assert all(child.children == [] for child in root.children)


def test_depth_four_reveals_leaf_below_default_limit(tree: Path) -> None:
    root = scan_directory(tree, depth=4)
    nested = root.children[1].children[0]

    assert _names(nested.children[0]) == ["leaf.txt"]
    assert nested.children[0].children[0].size == 7


def test_filter_keeps_matching_files_and_every_directory(tree: Path) -> None:
    (tree / "UPPER.PY").write_bytes(b"x")

    root = scan_directory(tree, pattern="*.py")

    assert _names(root) == ["docs", "src"]
    docs, src = root.children
    assert docs.children == []
    assert _names(src) == ["nested", "main.py"]
    nested = src.children[0]
    assert _names(nested) == ["deeper", "deep.py"]
    assert nested.children[0].children == []


def test_negative_depth_raises_value_error(tree: Path) -> None:
    with pytest.raises(ValueError, match="不能为负数"):
        scan_directory(tree, depth=-1)


def test_missing_or_non_directory_path_raises_domain_error(tree: Path) -> None:
    with pytest.raises(PathNotFoundError):
        scan_directory(tree / "missing")
    with pytest.raises(NotDirectoryError):
        scan_directory(tree / "README.md")


def _deny_scandir(monkeypatch: pytest.MonkeyPatch, denied: set[Path]) -> None:
    """只让指定目录在 os.scandir 时抛出 PermissionError。"""
    real_scandir = os.scandir
    denied_keys = {
        os.path.normcase(os.path.abspath(path)) for path in denied
    }

    def fake_scandir(
        path: str | os.PathLike[str],
    ) -> Iterator[os.DirEntry[str]]:
        key = os.path.normcase(os.path.abspath(os.fspath(path)))
        if key in denied_keys:
            raise PermissionError("模拟无权限")
        return real_scandir(path)

    monkeypatch.setattr(scanner.os, "scandir", fake_scandir)


def test_permission_errors_skip_dirs_and_keep_scanning(
    tree: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _deny_scandir(monkeypatch, {tree / "docs", tree / "src" / "nested"})

    report = scan_directory_with_report(tree)
    root = report.root

    docs, src, readme = root.children
    assert report.skipped_dirs == 2
    assert docs.children == []
    assert _names(src) == ["nested", "main.py"]
    assert src.children[0].children == []
    assert readme.name == "README.md"


def test_cli_skips_inaccessible_directory_and_prints_warning(
    tree: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    _deny_scandir(monkeypatch, {tree / "docs"})

    exit_code = cli.main([str(tree), "--no-color"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "docs/" in captured.out
    assert "notes.txt" not in captured.out
    assert "main.py" in captured.out
    assert captured.err == "警告：跳过 1 个无权限目录\n"
    assert "Traceback" not in captured.err


def test_cli_missing_path_prints_exact_error(
    tmp_path: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing = tmp_path / "missing"

    exit_code = cli.main([str(missing)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err == f"错误：路径不存在：{missing}\n"
    assert "Traceback" not in captured.err


def test_cli_rejects_file_path_with_chinese_error(
    tree: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    target = tree / "README.md"

    exit_code = cli.main([str(target)])
    captured = capsys.readouterr()

    assert exit_code == 1
    assert captured.out == ""
    assert captured.err == f"错误：不是目录：{target}\n"


@pytest.mark.parametrize("invalid_depth", ["-1", "abc", "1.5"])
def test_cli_rejects_negative_or_non_integer_depth(
    invalid_depth: str,
    tree: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main([str(tree), "--depth", invalid_depth])
    captured = capsys.readouterr()

    assert exc_info.value.code == 2
    assert "错误：参数 --depth：必须是非负整数" in captured.err
    assert captured.out == ""
    assert "Traceback" not in captured.err


def test_cli_argument_errors_are_translated_to_chinese(
    tree: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    with pytest.raises(SystemExit) as exc_info:
        cli.main([str(tree), "--depth"])
    captured = capsys.readouterr()

    assert exc_info.value.code == 2
    assert "错误：参数 --depth：缺少参数值" in captured.err

    with pytest.raises(SystemExit) as exc_info:
        cli.main([str(tree), "--bogus"])
    captured = capsys.readouterr()

    assert exc_info.value.code == 2
    assert "错误：无法识别的参数：--bogus" in captured.err
    assert "Traceback" not in captured.err


def test_cli_combines_filter_depth_size_and_no_color(
    tree: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    argv = [
        str(tree),
        "--depth",
        "2",
        "--filter",
        "*.py",
        "--size",
        "--no-color",
    ]

    exit_code = cli.main(argv)
    captured = capsys.readouterr()

    expected = "\n".join(
        [
            "root/",
            "├── docs/",
            "└── src/",
            "    ├── nested/",
            "    └── main.py (1.5 KB)",
        ]
    )
    assert exit_code == 0
    assert captured.out == expected + "\n"
    assert captured.err == ""


def test_cli_uses_color_by_default(
    tree: Path,
    capsys: pytest.CaptureFixture[str],
) -> None:
    exit_code = cli.main([str(tree), "--depth", "0"])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert captured.out == "\033[1;34mroot/\033[0m\n"
    assert captured.err == ""


def _feed_inputs(
    monkeypatch: pytest.MonkeyPatch,
    answers: list[str],
) -> list[str]:
    """用预设回答替换 input，并记录每次提示文字。"""
    prompts: list[str] = []

    def fake_input(prompt: str = "") -> str:
        prompts.append(prompt)
        return answers.pop(0)

    monkeypatch.setattr("builtins.input", fake_input)
    return prompts


def test_interactive_no_args_accepts_quoted_path_and_waits_for_enter(
    tree: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompts = _feed_inputs(monkeypatch, [f'  "{tree}"  ', ""])
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: True)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "dirviz 目录树查看器（交互模式）" in captured.out
    assert "\033[1;34mroot/\033[0m" in captured.out
    assert "docs/" in captured.out
    assert "main.py" in captured.out
    assert "main.py (" not in captured.out
    assert "leaf.txt" not in captured.out
    assert captured.err == ""
    assert prompts == [
        "目录（回车=当前目录，q=退出）：",
        "按回车键退出...",
    ]


def test_interactive_reprompts_after_bad_paths_and_accepts_single_quotes(
    tree: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    missing = tree / "missing"
    readme = tree / "README.md"
    prompts = _feed_inputs(
        monkeypatch,
        [str(missing), str(readme), f"'{tree}'", ""],
    )
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: True)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert f"错误：路径不存在：{missing}\n" in captured.err
    assert f"错误：不是目录：{readme}\n" in captured.err
    assert "Traceback" not in captured.err
    assert len(prompts) == 4
    assert prompts[0] == prompts[1] == prompts[2]
    assert prompts[3] == "按回车键退出..."
    assert "main.py" in captured.out


def test_interactive_empty_input_views_current_directory(
    tree: Path,
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.chdir(tree)
    _feed_inputs(monkeypatch, ["", ""])
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: True)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert "\033[1;34mroot/\033[0m" in captured.out
    assert "docs/" in captured.out
    assert captured.err == ""


def test_interactive_q_quits_without_scanning(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    prompts = _feed_inputs(monkeypatch, [" q "])
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: True)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 0
    assert len(prompts) == 1
    assert "交互模式" in captured.out
    assert "├──" not in captured.out
    assert captured.err == ""


def test_interactive_ctrl_c_exits_without_traceback(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    def interrupt(prompt: str = "") -> str:
        raise KeyboardInterrupt

    monkeypatch.setattr("builtins.input", interrupt)
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: True)

    exit_code = cli.main([])
    captured = capsys.readouterr()

    assert exit_code == 130
    assert "已取消。" in captured.err
    assert "Traceback" not in captured.err


def test_no_arguments_without_terminal_keeps_original_error(
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    monkeypatch.setattr(cli, "_is_interactive_terminal", lambda: False)

    with pytest.raises(SystemExit) as exc_info:
        cli.main([])
    captured = capsys.readouterr()

    assert exc_info.value.code == 2
    assert "错误：缺少必需参数：<path>" in captured.err
    assert captured.out == ""
    assert "Traceback" not in captured.err
