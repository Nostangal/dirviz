from __future__ import annotations

import pytest

from dirviz.formatter import format_size, format_tree
from dirviz.scanner import Node

BLUE = "\033[1;34m"
RESET = "\033[0m"


@pytest.mark.parametrize(
    ("size", "expected"),
    [
        (0, "0 B"),
        (1, "1 B"),
        (1023, "1023 B"),
        (1024, "1 KB"),
        (1536, "1.5 KB"),
        (1024**2, "1 MB"),
        (1572864, "1.5 MB"),
        (1048575, "1 MB"),
        (1024**3, "1 GB"),
        (1024**4, "1024 GB"),
    ],
)
def test_format_size_boundaries(size: int, expected: str) -> None:
    assert format_size(size) == expected


def test_format_size_rejects_negative() -> None:
    with pytest.raises(ValueError, match="不能为负数"):
        format_size(-1)


def _sample_tree() -> Node:
    return Node(
        name="root",
        is_dir=True,
        children=[
            Node(
                name="src",
                is_dir=True,
                children=[
                    Node(name="main.py", is_dir=False, size=1536),
                    Node(name="utils.py", is_dir=False, size=12),
                ],
            ),
            Node(name="README.md", is_dir=False, size=1023),
        ],
    )


def test_format_tree_renders_branches_and_sizes() -> None:
    expected = "\n".join(
        [
            "root/",
            "├── src/",
            "│   ├── main.py (1.5 KB)",
            "│   └── utils.py (12 B)",
            "└── README.md (1023 B)",
        ]
    )

    assert format_tree(_sample_tree(), show_size=True, color=False) == expected


def test_format_tree_hides_sizes_by_default() -> None:
    rendered = format_tree(_sample_tree(), color=False)

    assert rendered == "\n".join(
        [
            "root/",
            "├── src/",
            "│   ├── main.py",
            "│   └── utils.py",
            "└── README.md",
        ]
    )
    assert "(" not in rendered


def test_format_tree_color_only_wraps_directory_names() -> None:
    colored = format_tree(_sample_tree(), show_size=True, color=True)

    assert f"{BLUE}root/{RESET}" in colored
    assert f"{BLUE}src/{RESET}" in colored
    assert f"{BLUE}main.py{RESET}" not in colored
    assert "main.py (1.5 KB)" in colored


def test_format_tree_disabling_color_keeps_text_and_layout() -> None:
    colored = format_tree(_sample_tree(), show_size=True, color=True)
    plain = format_tree(_sample_tree(), show_size=True, color=False)

    assert colored.replace(BLUE, "").replace(RESET, "") == plain
    assert "\033[" not in plain


def test_format_tree_empty_directory_and_drive_root() -> None:
    assert format_tree(Node("empty", True), color=False) == "empty/"
    assert format_tree(Node("D:\\", True), color=False) == "D:\\"
