"""记忆层：结果裁剪 + 历史压缩

两个动作，都不调模型：

    trim(text)           单次工具返回太长就头尾保留
    squash(messages)     早于最近 N 条的工具返回压成一行摘要
    over_budget(tokens)  上下文占用到线了没有

关键取舍：**只压缩 content，绝不删除消息**。
这样 tool_call 和 tool 消息的配对永远成立，不会出现「压缩后接口 400」那一类事故。
用设计规避，而不是事后补救。

代价要说清：压缩是有损的。被压过的工具结果模型再也看不见，
如果答案藏在早期结果里，压缩会让它答不出来。所以阈值要松、介入要晚。
"""

from src import trace


WINDOW = 32000          # 模型上下文窗口，按实际模型改
SOFT_RATIO = 0.7        # 到 70% 触发压缩
SOFT_TOKENS = int(WINDOW * SOFT_RATIO)

TOOL_CHARS = 2000       # 单次工具返回的硬上限
HEAD_CHARS = 1400
KEEP_TAIL = 4           # 最近 4 条消息不压缩（约 2 轮）
SQUASH_CHARS = 120      # 压缩后保留的字符数


def trim(text: str, limit: int = TOOL_CHARS) -> str:
    """头尾保留，中间省略。零判断开销，不调模型
    """
    if len(text) <= limit:
        return text
    head = text[:HEAD_CHARS]
    tail_len = max(0, limit - HEAD_CHARS - 100)
    tail = text[-tail_len:] if tail_len else ''
    omitted = len(text) - len(head) - len(tail)
    return f'{head}\n...[省略 {omitted} 字符]...\n{tail}'


def squash(messages: list, keep_tail: int = KEEP_TAIL) -> list:
    """把较早的工具返回压成一行摘要，就地修改并返回

    只动 role == 'tool' 且超长的消息；assistant 的 tool_calls 原样保留。
    """
    boundary = max(0, len(messages) - keep_tail)
    squashed = 0
    for message in messages[:boundary]:
        content = message.get('content')
        if message.get('role') != 'tool' or not isinstance(content, str):
            continue
        if len(content) <= SQUASH_CHARS:
            continue
        message['content'] = content[:SQUASH_CHARS] + '…[已压缩]'
        squashed += 1

    if squashed:
        trace.record('squash', messages=len(messages), squashed=squashed)
    return messages


def over_budget(prompt_tokens: int) -> bool:
    return prompt_tokens >= SOFT_TOKENS
