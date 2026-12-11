"""循环里两段最容易出事的纯逻辑：失败回填、工具结果裁剪

这两段都不调模型，所以必须被单独测到 —— 出问题时它们是最可疑的地方。
"""

from src import loop, settings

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
