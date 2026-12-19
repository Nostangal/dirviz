# dirviz

## 1. 一句话简介与效果

`dirviz` 是一个只用 Python 标准库编写的目录树可视化命令行工具，能按层数浏览目录、按通配符筛选文件、显示文件大小，并用颜色区分目录。

下面是用它查看本项目源码的实际输出：

```text
$ dirviz src --filter "*.py" --size --no-color
src/
└── dirviz/
    ├── __init__.py (490 B)
    ├── cli.py (4.4 KB)
    ├── formatter.py (2.2 KB)
    └── scanner.py (3.9 KB)
```

## 2. 安装与用法

需要 Python 3.10 或更高版本。运行时零第三方依赖，只有运行测试时才需要 pytest。

在项目根目录执行：

```bash
# 安装命令行入口 dirviz
python -m pip install -e .

# 安装后可在任意目录调用
dirviz --help

# 安装测试依赖并运行全部测试
python -m pip install -e ".[dev]"
python -m pytest
```

### 无参数交互模式（Windows 独立版 EXE 可直接双击）

在真实终端中不带参数运行 `dirviz`，或直接双击打包好的 Windows 独立版 `dist\dirviz.exe`，会进入交互模式。它使用默认的 3 层深度、彩色目录名，不显示文件大小；需要其他选项时，按下面的命令行格式传参。`dirviz.exe` 需要与同目录的 `_internal` 文件夹一起使用；复制到其他电脑时请复制整个 `dist` 文件夹。

```text
$ dirviz

dirviz 目录树查看器（交互模式）
把文件夹拖进窗口，或输入目录路径后按回车。
直接按回车查看当前目录；输入 q 退出。
默认显示 3 层，目录为蓝色，文件不显示大小。

目录（回车=当前目录，q=退出）：D:\projects\demo

demo/
├── docs/
│   ├── guide.md
│   └── notes.txt
└── src/
    ├── main.py
    └── utils.py

按回车键退出...
```

- 可以直接把文件夹拖进终端窗口；路径首尾的空白及成对单引号、双引号会被清理。
- 直接按回车查看当前目录；输入 `q` 退出。路径不存在或指向文件时，会提示中文错误并继续询问。
- 显示目录树后会等待回车再退出，因此双击 EXE 时窗口不会一闪而过；按 `Ctrl+C` 可随时取消，不打印 traceback。
- 交互模式只在“没有参数，且标准输入输出都是真实终端”时启用。管道、重定向或自动化调用仍按原规则报告缺少参数并返回 2；任何带参数的命令行为与退出码不变。

命令格式：

```text
dirviz <path> [--depth N] [--filter PATTERN] [--size] [--no-color]
```

| 参数 | 默认值 | 作用 |
| --- | --- | --- |
| `<path>` | 必填 | 要显示的目录 |
| `--depth N` | `3` | 根目录以下最多显示的层数；根目录是第 0 层，`0` 只显示根目录 |
| `--filter PATTERN` | 不过滤 | 只显示文件名匹配通配符的文件；目录始终显示并继续向下扫描 |
| `--size` | 关闭 | 在每个文件后追加 `(大小)`，自动换算为 B、KB、MB、GB |
| `--no-color` | 关闭 | 不输出 ANSI 颜色，方便管道和重定向 |

逐个参数示例：

```bash
dirviz .                                      # 默认：显示 3 层，目录为蓝色
dirviz . --depth 1                            # 只看根目录和直接子项
dirviz . --depth 0                            # 只看根目录
dirviz . --filter "*.py"                      # 只看文件名匹配 *.py 的文件
dirviz . --size                               # 文件后显示大小
dirviz . --no-color                           # 纯文本输出
dirviz . --no-color > tree.txt                # 保存为文本文件
dirviz src --depth 2 --filter "*.py" --size --no-color   # 参数可以组合
```

行为约定：

- 每一层先列目录、再列文件，组内按名称排序（不区分大小写，名称完全相同大小写时按原字符串决出顺序）。
- `--filter` 只匹配文件名（不含路径），区分大小写，支持 `*`、`?` 和 `[...]`。没有匹配文件的目录仍会显示。
- 大小为 1024 进制：B 显示整数，KB/MB/GB 最多保留一位小数并去掉末尾的 `.0`，例如 `1024` 显示为 `1 KB`、`1572864` 显示为 `1.5 MB`。超过 GB 后仍以 GB 表示，例如 `1024 GB`。
- 默认输出 ANSI 颜色，仅目录名带颜色；重定向或管道场景请加 `--no-color`。
- 符号链接不跟随，按普通条目处理，避免目录链接造成循环。

错误处理与退出码：

| 情况 | 输出 | 退出码 |
| --- | --- | --- |
| 路径不存在 | `错误：路径不存在：<path>`（标准错误） | `1` |
| 路径是文件 | `错误：不是目录：<path>`（标准错误） | `1` |
| `--depth` 是负数或非整数、缺少参数、未知选项 | 中文参数提示（标准错误），不打印 traceback | `2` |
| 某个子目录无权限 | 跳过它并继续，标准错误末尾提示 `警告：跳过 N 个无权限目录` | `0` |

例如：

```text
$ dirviz missing
错误：路径不存在：missing
$ dirviz . --depth -1
错误：参数 --depth：必须是非负整数，收到：'-1'
```

（实际报错前会先打印一行 `usage:` 用法说明；提示位于标准错误，目录树位于标准输出。）

## 3. 项目结构说明

```text
dirviz/
├── README.md
├── LICENSE
├── pyproject.toml
├── .gitignore
├── src/
│   └── dirviz/
│       ├── __init__.py
│       ├── cli.py
│       ├── scanner.py
│       └── formatter.py
└── tests/
    ├── test_scanner.py
    └── test_formatter.py
```

| 文件 | 职责 |
| --- | --- |
| `src/dirviz/scanner.py` | 递归遍历文件系统，按层数与文件名过滤，返回 `Node` 或扫描报告；跳过无权限目录并计数；不打印任何内容 |
| `src/dirviz/formatter.py` | 把 `Node` 渲染成文本，负责树枝符号、文件大小和 ANSI 颜色；不访问文件系统 |
| `src/dirviz/cli.py` | 用 argparse 解析参数，调用扫描与渲染，只在这里读写标准输出/标准错误并决定退出码 |
| `src/dirviz/__init__.py` | 导出公开接口：`Node`、`ScanReport`、`scan_directory`、`format_size`、`format_tree` 等 |
| `tests/test_scanner.py` | 用 `tmp_path` 验证遍历、排序、大小、默认层数、深度限制、过滤、异常和权限跳过，并覆盖 CLI 交互 |
| `tests/test_formatter.py` | 验证大小边界、树枝布局、彩色开关和纯文本输出 |
| `pyproject.toml` | 包元数据、`[project.scripts]` 的 `dirviz` 命令入口、pytest 的 `src` 路径配置 |

核心数据结构：

```python
@dataclass
class Node:
    name: str
    is_dir: bool
    size: int = 0
    children: list[Node] = field(default_factory=list)
```

`size` 只对文件有意义，目录为 0；文件的 `children` 为空。扫描元数据不放进树节点：另有 `ScanReport(root: Node, skipped_dirs: int = 0)`，CLI 用 `scan_directory_with_report()` 取得目录树和跳过次数；`scan_directory()` 仍直接返回 `Node`，方便只需要树的调用方和单元测试使用。

## 4. 设计思路

数据单向流动，三个模块各管一件事：

```text
argv → cli.py 解析参数 → scanner.scan_directory_with_report() → ScanReport
     → report.root 是一棵 Node 树 → formatter.format_tree() → 字符串 → cli.py 输出
     → report.skipped_dirs 决定是否提示跳过的目录数
```

**为什么分 scanner / formatter / cli 三层？**

1. **扫描层只管文件系统。** `scanner.py` 把目录读取、深度截断、通配符匹配、排序、权限跳过都收在内部，不打印也不决定退出码。它只抛出或返回结果，因此可以直接传入 `tmp_path` 做单元测试，也可以被别的界面复用。`Node` 只描述树，`ScanReport` 单独携带“跳过了几个目录”的扫描元数据，渲染层因此不必理解权限错误。
2. **渲染层只管字符串。** `formatter.py` 只接收 `Node`，不碰 `os`、`pathlib` 或终端，所以不用造真实目录就能测大小边界、树形前缀和颜色开关；颜色逻辑也不会污染遍历逻辑。
3. **命令行层只管交互边界。** `cli.py` 解析参数、把扫描异常转成友好的中文错误、调用渲染并打印，退出码的约定只在这里出现。以后若换成网页或其他界面，只需替换这一层。

无参数交互模式也只是 `cli.py` 的另一个入口：它收集一个路径后，仍调用与命令行模式相同的扫描、渲染和错误转换函数，`scanner.py` 与 `formatter.py` 不需要知道终端交互的存在。

异常按“谁能处理谁处理”划分：`--depth` 在参数解析时校验为非负整数，不合法就以退出码 2 给出中文说明；不存在的路径、文件路径由扫描层抛出 `PathNotFoundError` / `NotDirectoryError`，CLI 转为指定的中文错误并返回 1；遍历中遇到的 `PermissionError` 被视为可恢复的局部失败，跳过该目录、保留其余结果，并由扫描层通过 `ScanReport.skipped_dirs` 把次数汇总给 CLI。其他读取阶段出现的 `OSError` 也会在 CLI 边界被转成中文错误，不让 traceback 直接暴露给用户。
