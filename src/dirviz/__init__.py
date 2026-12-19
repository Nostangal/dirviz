"""dirviz：把目录树变成可读文本。"""

from .formatter import format_size, format_tree
from .scanner import (
    Node,
    NotDirectoryError,
    PathNotFoundError,
    ScanReport,
    ScanError,
    scan_directory,
    scan_directory_with_report,
)

__version__ = "0.1.0"
__all__ = [
    "Node",
    "NotDirectoryError",
    "PathNotFoundError",
    "ScanReport",
    "ScanError",
    "format_size",
    "format_tree",
    "scan_directory",
    "scan_directory_with_report",
]
