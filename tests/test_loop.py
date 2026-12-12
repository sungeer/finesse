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


def test_over_budget_gets_latest_round_occupancy(monkeypatch):
    """记忆层预算看的是上一轮的实际上下文占用，不是多轮累加的计费值

    每轮的 prompt_tokens 本身就包含之前所有轮的消息，所以第 3 轮看到
    1800 才是真实占用；累加会得到 2800，触发压缩触发得太早。
    """
    usages = [
        {'prompt_tokens': 1000, 'total_tokens': 1000},
        {'prompt_tokens': 1800, 'total_tokens': 800},
        {'prompt_tokens': 2500, 'total_tokens': 700},
    ]
    checks = [
        {'ok': False, 'reason': '数值与口径不一致', 'diffs': []},
        {'ok': False, 'reason': '数值与口径不一致', 'diffs': []},
        {'ok': True, 'reason': '通过', 'diffs': []},
    ]
    seen = []

    monkeypatch.setattr(loop.client, 'complete', lambda *a, **k: ({'role': 'assistant', 'content': 'done'}, usages.pop(0)))
    monkeypatch.setattr(loop.verify, 'check', lambda: checks.pop(0))
    monkeypatch.setattr(loop.memory, 'over_budget', lambda tokens: seen.append(tokens) or False)

    loop.run('task', settings.Harness(max_rounds=3, loop_guard=False, trace=False))

    assert seen == [0, 1000, 1800]


def test_tool_message_trims_when_memory_on():
    on = loop._tool_message('c1', 'x' * 5000, settings.Harness(memory=True))
    off = loop._tool_message('c1', 'x' * 5000, settings.Harness(memory=False))
    assert len(on['content']) < len(off['content'])
    assert on['tool_call_id'] == 'c1'
