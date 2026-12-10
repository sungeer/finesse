"""记忆层的用例：裁剪只动 content，不动消息条数和配对关系

配对关系是这个项目里最容易出事的地方：tool_calls 和 tool 消息必须一一对应，
压缩时如果删了任何一条消息，下一轮请求就会 400。
"""

from src import memory


def test_trim_leaves_short_text_alone():
    assert memory.trim('短文本') == '短文本'


def test_trim_keeps_head_and_tail():
    text = 'A' * 5000
    result = memory.trim(text)
    assert len(result) < len(text)
    assert '省略' in result
    assert result.startswith('AAAA')


def test_squash_only_touches_old_tool_messages():
    messages = [
        {'role': 'system', 'content': 's'},
        {'role': 'tool', 'tool_call_id': '1', 'content': 'X' * 5000},
        {'role': 'assistant', 'content': 'a', 'tool_calls': [{'id': '1'}]},
        {'role': 'tool', 'tool_call_id': '2', 'content': 'Y' * 5000},
        {'role': 'assistant', 'content': 'tail'},
    ]
    before = len(messages)

    memory.squash(messages, keep_tail=2)

    assert len(messages) == before
    assert messages[1]['content'].endswith('…[已压缩]')
    # 最近两条不动
    assert messages[3]['content'] == 'Y' * 5000
    # assistant 的 tool_calls 原样保留
    assert messages[2]['tool_calls'] == [{'id': '1'}]


def test_over_budget_threshold():
    assert not memory.over_budget(0)
    assert memory.over_budget(memory.SOFT_TOKENS)
