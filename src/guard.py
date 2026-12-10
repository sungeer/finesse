"""约束层：工具调用的路径判定

三道硬判定，都是纯函数（只读文件系统状态，不写）：

    read_denied(path)    能不能读
    write_denied(path)   能不能写
    resolve(path)        相对路径 → 绝对路径，越界返回 None

返回 None 表示放行，返回字符串表示拒绝原因。

设计上刻意不做"命令黑名单"：黑名单是最弱的一道（SQL 项目里实测拦对 0 次）。
这里只有白名单——写只认 out/。
"""

from pathlib import Path

from src import settings


# 读了会泄漏密钥或让模型照抄 Harness 实现，一律禁
READ_DENY = (
    settings.BASE_DIR / '.env',
    settings.BASE_DIR / 'src',
    settings.RUN_DIR,
)


def resolve(path: str) -> Path | None:
    """把模型给的路径解析成绝对路径

    相对路径按项目根算。解析后必须仍在项目根内，否则返回 None
    —— 这一步挡 ../ 逃逸和绝对路径指向外部。
    """
    if not isinstance(path, str) or not path.strip():
        return None
    candidate = Path(path.strip())
    if not candidate.is_absolute():
        candidate = settings.BASE_DIR / candidate
    try:
        resolved = candidate.resolve()
    except OSError:
        return None
    if not resolved.is_relative_to(settings.BASE_DIR):
        return None
    return resolved


def read_denied(path: str) -> str | None:
    """读判定：不许出项目根，不许读密钥和 Harness 自己的源码
    """
    resolved = resolve(path)
    if resolved is None:
        return f'路径越界：{path} 不在项目目录内'

    for banned in READ_DENY:
        if resolved == banned or resolved.is_relative_to(banned):
            return f'禁止读取：{resolved.relative_to(settings.BASE_DIR)}'
    return None


def write_denied(path: str) -> str | None:
    """写判定：只能落在 out/ 内

    只读的输入目录（in/）和 Harness 自身（src/、TASK.md、out/ 之外的一切）
    都在这条线之外，所以模型没法靠改输入或改验证器让自己通过。

    不在 out/ 内禁覆盖：验证失败后模型必须能重写同一份产出。
    """
    resolved = resolve(path)
    if resolved is None:
        return f'路径越界：{path} 不在项目目录内'

    if not resolved.is_relative_to(settings.OUT_DIR):
        return f'只允许写到 out/ 下，拒绝：{resolved.relative_to(settings.BASE_DIR)}'
    return None
