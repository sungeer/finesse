"""循环里两段最容易出事的纯逻辑：消息规整、失败回填

这两段都不调模型，所以必须被单独测到 —— 出问题时它们是最可疑的地方。
"""

from src import loop, settings

def test_clean_keeps_tool_calls_pairing():
    message = {
        'role': 'assistant',
        'content': None,
        'tool_calls': [
            {'id': 'c1', 'function': {'name': 'read', 'arguments': '{"path":"in"}'}},
        ],
    }
    cleaned = loop._clean(message)
    assert cleaned['content'] == ''
    assert cleaned['tool_calls'][0]['id'] == 'c1'
    assert cleaned['tool_calls'][0]['function']['name'] == 'read'


def test_clean_fills_missing_call_id():
    message = {'role': 'assistant', 'tool_calls': [{'function': {'name': 'read', 'arguments': '{}'}}]}
    assert loop._clean(message)['tool_calls'][0]['id'] == 'call_0'


def test_feedback_does_not_leak_the_right_answer():
    check = {'ok': False, 'reason': '数值与口径不一致', 'diffs': ['gmv 不一致（你写的是 1.0）']}
    text = loop._feedback(check)
    # 只说错在哪，不出现期望值
    assert '1.0' in text
    assert '期望' not in text and '应该是' not in text
    assert '标准答案' not in text


def test_tool_message_trims_when_memory_on():
    on = loop._tool_message('c1', 'x' * 5000, settings.Harness(memory=True))
    off = loop._tool_message('c1', 'x' * 5000, settings.Harness(memory=False))
    assert len(on['content']) < len(off['content'])
    assert on['tool_call_id'] == 'c1'
