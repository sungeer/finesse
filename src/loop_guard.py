"""反馈层之二：循环守卫

只做两件事，都不调模型：

    State.failed(content)    记一次工具结果是成功还是失败
    State.check(tool_calls)  该不该介入，以及要说的话（None 表示不介入）

signature(tool_call) 只是 check 用的辅助函数，把一次调用压成可比较的字符串。

介入方式是**注入一条提醒**，不是阻断。
阻断会让模型失去自己调整策略的空间；阈值要松，介入要晚。

代价：阈值松了就可能在简单任务上永远不触发。
这不是 bug，是"没有机会触发"——要验证它必须先造出失败场景。
"""

import json

from src import trace

REPEAT_LIMIT = 2  # 同一签名出现第 3 次就介入
FAIL_LIMIT = 3  # 连续 3 次工具失败就介入


def signature(tool_call: dict) -> str:
    """把一次工具调用压成可比较的字符串

    arguments 是 JSON 字符串，键顺序可能不同，所以先 sort_keys 再序列化。
    """
    function = tool_call.get('function') or {}
    args = function.get('arguments') or ''
    try:
        args = json.dumps(
            json.loads(args),
            sort_keys=True,
            ensure_ascii=False
        )
    except ValueError:
        pass
    return f'{function.get("name")}::{args}'


class State:
    """一次 run 的守卫状态

    用实例而不是模块级变量：不用 global，也不用担心两次 run 互相污染。
    """

    def __init__(self):
        self.seen = {}
        self.failures = 0
        self.interventions = 0

    def failed(self, content: str) -> None:
        if content.startswith('ERROR') or content.startswith('DENIED'):
            self.failures += 1
        else:
            self.failures = 0

    def check(self, tool_calls: list) -> str | None:
        """返回要注入的提醒，None 表示不介入
        """
        # 记签名
        for tool_call in tool_calls:
            key = signature(tool_call)
            self.seen[key] = self.seen.get(key, 0) + 1

        # 查重复
        repeated = [
            key for key, count in self.seen.items()
            if count > REPEAT_LIMIT
        ]
        if repeated:
            self.interventions += 1
            trace.record(
                'loop_guard',
                kind='repeat',
                signature=repeated[0][:120]
            )
            return (
                '同一条工具调用已经重复了多次，说明当前路径走不通。'
                '换一种做法：先 read 一下目录确认有哪些文件，或者检查参数。'
            )

        # 查连败
        if self.failures >= FAIL_LIMIT:
            self.failures = 0
            self.interventions += 1
            trace.record('loop_guard', kind='fail_streak', count=FAIL_LIMIT)
            return '连续多次工具调用失败。先停下来核对路径和文件名，不要继续试错。'

        return None
