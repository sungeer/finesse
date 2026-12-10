"""工具层：两个工具，read 和 write

刻意只有两个：
    read   文件和目录两用（省掉 list/grep）
    write  只能落 out/（省掉 edit —— edit 的本质是 read 全文 + write 覆盖）

没有 bash：它是万能口子，一旦存在，约束层就只能退回命令黑名单，
而黑名单是最弱的一道（SQL 项目里实测拦对 0 次）。

工具函数只负责"干活"，路径判定交给 guard，裁剪交给 memory，
编排（谁先谁后、失败怎么办）交给 loop。
"""

from pathlib import Path

from src import guard, settings


# 单次 read 的硬上限，防止一个超大文件把上下文撑爆
MAX_LINES = 500

# 单行超长说明大概率是二进制或压缩过的数据，直接拒绝而不是截断
MAX_LINE_CHARS = 2000


def read(path: str, offset: int = 0, limit: int = 0, check: bool = True) -> str:
    """读文件（带行号）或列目录。返回给模型看的文本

    offset 从 1 算起，0 表示从头；limit 为 0 表示读到结尾。
    check=False 关掉路径判定 —— 只给“关掉约束层”的对照用。
    """
    if check:
        denied = guard.read_denied(path)
        if denied:
            return f'ERROR(read): {denied}'

    target: Path = guard.resolve(path)
    if not target.exists():
        return f'ERROR(read): 不存在 {path}'

    if target.is_dir():
        entries = sorted(item.name + ('/' if item.is_dir() else '') for item in target.iterdir())
        return f'{path}/ 共 {len(entries)} 项：\n' + '\n'.join(entries)

    try:
        text = target.read_text(encoding='utf-8')
    except UnicodeDecodeError as exc:
        return f'ERROR(read): 不是 UTF-8 文本，{path} — {exc}'

    lines = text.splitlines()
    total = len(lines)

    for index, line in enumerate(lines):
        if len(line) > MAX_LINE_CHARS:
            return (
                f'ERROR(read): {path} 第 {index + 1} 行有 {len(line)} 字符'
                f'（上限 {MAX_LINE_CHARS}），像二进制文件，拒绝返回'
            )

    if offset < 0 or limit < 0:
        return 'ERROR(read): offset 和 limit 都不能为负数'
    if offset > total:
        return f'ERROR(read): offset={offset} 超出范围，共 {total} 行'

    start = max(0, offset - 1)
    stop = total if limit == 0 else min(start + limit, total)
    stop = min(stop, start + MAX_LINES)

    if start >= stop:
        return f'ERROR(read): 区间为空，{path} 共 {total} 行'

    body = '\n'.join(f'{n:>5}\t{lines[n - 1]}' for n in range(start + 1, stop + 1))
    header = f'{path}  行 {start + 1}-{stop} / 共 {total} 行'
    if stop < total:
        header += f'（还有 {total - stop} 行没读，用 offset={stop + 1} 继续）'
    return f'{header}\n{body}'


def write(path: str, content: str, check: bool = True) -> str:
    """把完整内容写到 out/ 下的文件

    允许覆盖：out/ 是产出目录，验证失败后模型必须能重写同一份文件。
    """
    if check:
        denied = guard.write_denied(path)
        if denied:
            return f'ERROR(write): {denied}'

    target: Path = guard.resolve(path)
    try:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(content, encoding='utf-8')
    except OSError as exc:
        return f'ERROR(write): {exc}'

    return f'已写入 {path}，{len(content)} 字符'


FUNCS = {
    'read': read,
    'write': write,
}


def call(name: str, params: dict, check: bool = True) -> str:
    """按名字调用工具，参数已经过 tool_schema.validate

    check 原样透传给工具，用它控制要不要做路径判定（即约束层开关）。
    """
    func = FUNCS.get(name)
    if func is None:
        return f'ERROR: 未知工具 {name}'
    return func(**params, check=check)


def listing() -> str:
    """in/ 的文件清单，用于上下文层的"内嵌 or 探测"两种做法
    """
    if not settings.IN_DIR.exists():
        return '(in/ 不存在)'
    return '\n'.join(sorted(item.name for item in settings.IN_DIR.iterdir()))
