"""① 循环：一次任务的完整生命周期

五步闭环，每一轮都一样：

    1. 记忆层：预算到线就把历史工具结果压一压
    2. 调模型：带上工具定义
    3. 有没有 tool_calls？
         有 → 逐个过门禁 → 执行 → 结果回填 → 下一轮
         没有 → 模型认为做完了 → 交给验证层
    4. 验证通过 → 收尾
       验证不通过 → 把差异回填给模型，让它重做
    5. 轮次用完 → 收尾，这个结果不当作成功

注意：验证不通过时的回填只给差异、不给正确值（见 verify.py）。

这个函数的返回值就是整条链路的唯一观测点，也是 trace 数据集的外层结构。
"""

from src import (
    client,
    loop_guard,
    memory,
    prompt,
    tool_schema,
    tools,
    trace,
    verify
)
from src.settings import Harness


def _clean(message: dict) -> dict:
    """把模型的回复规整成能回填给接口的样子

    接口对 assistant 消息的结构敏感：多带的字段、None 的 content
    都可能让下一轮 400。这里只留需要的三样。
    """
    cleaned = {'role': message.get('role') or 'assistant'}
    content = message.get('content')
    cleaned['content'] = content if isinstance(content, str) else ''
    if message.get('tool_calls'):
        cleaned['tool_calls'] = [
            {
                'id': call.get('id') or f'call_{index}',
                'type': 'function',
                'function': {
                    'name': (call.get('function') or {}).get('name', ''),
                    'arguments': (call.get('function') or {}).get('arguments', '{}'),
                },
            }
            for index, call in enumerate(message['tool_calls'])
        ]
    return cleaned


def _tool_message(call_id: str, content: str, config) -> dict:
    """工具结果的回填消息；记忆层的裁剪在这里发生

    裁剪放在这一层而不是工具内部：工具只负责"取到什么"，
    要不要裁剪是 Harness 的策略。
    """
    if config.memory:
        content = memory.trim(content)

    tool_message = {
        'role': 'tool',
        'tool_call_id': call_id,
        'content': content
    }
    return tool_message


def _execute(tool_call: dict, config, state) -> str:
    """执行一次工具调用：门禁 → 工具 → 记录
    """
    function = tool_call.get('function') or {}
    name = function.get('name', '')

    if config.tool_args:
        # 2 参数门禁
        params, error = tool_schema.validate(name, function.get('arguments'))
    else:
        params, error = {}, None

    if error:
        content = f'ERROR({name}): {error}'
    else:
        # 3 路径判定在工具里
        # check=config.guard：约束层开关直接传给工具，工具自己决定判不判
        content = tools.call(name, params, check=config.guard)

    # 7 记失败
    state.failed(content)
    return content


def _feedback(check: dict) -> str:
    """验证失败的回填文本：只说哪里不一致，不给正确值
    """
    lines = ['out/report.json 没有通过校验，问题如下：']
    lines.extend(f'- {item}' for item in check['diffs'] or [check['reason']])
    lines.append('请重新核对 in/ 里的数据，用 read 重新读需要的行，然后重写 out/report.json。')
    return '\n'.join(lines)


def run(task: str, config: Harness) -> dict:
    """跑一次任务，返回结构化结果
    """
    context_listing = config.context_listing
    system_prompt = prompt.system(context_listing)
    messages = [
        {'role': 'system', 'content': system_prompt},
        {'role': 'user', 'content': task},
    ]

    usage_total: dict = {}
    tool_calls_total = 0
    rounds = 0
    retries = 0
    stop = 'max_rounds'
    answer = ''
    state = loop_guard.State()

    max_rounds = config.max_rounds
    for round_no in range(1, max_rounds + 1):
        rounds = round_no

        prompt_tokens = usage_total.get('prompt_tokens', 0)
        if config.memory and memory.over_budget(prompt_tokens):
            memory.squash(messages)

        tool_defs = tool_schema.TOOLS
        message, usage = client.complete(messages, tool_defs)  # touch llm
        trace.usage_add(usage_total, usage)  # sum token
        message = _clean(message)
        messages.append(message)

        tool_calls = message.get('tool_calls') or []

        # 4 check if tool usage is required
        if tool_calls:
            # use multiple tools
            for tool_call in tool_calls:
                content = _execute(tool_call, config, state)  # using tool
                tool_calls_total += 1
                call_id = tool_call['id']
                # tool msg and memory trim
                tool_msg = _tool_message(call_id, content, config)
                messages.append(tool_msg)
                if config.trace:
                    trace.record(
                        'tool',
                        tool=(tool_call.get('function') or {}).get('name', ''),
                        chars=len(content),
                        failed=content.startswith(('ERROR', 'DENIED')),
                    )

            hint = state.check(tool_calls) if config.loop_guard else None
            if hint:
                messages.append({'role': 'user', 'content': hint})
            continue

        answer = message.get('content') or ''

        if not config.verify:
            stop = 'done'
            break

        check = verify.check()
        # 5 check passed
        if check['ok']:
            stop = 'verified'
            break

        # 5 check failed
        retries += 1
        if config.trace:
            trace.record('verify_failed', round=round_no, diffs=check['diffs'] or [check['reason']])
        # 把差异回填成 user 消息
        messages.append({'role': 'user', 'content': _feedback(check)})

    if config.trace:
        trace.record(
            'final',
            stop=stop,
            rounds=rounds,
            tools=tool_calls_total,
            retries=retries,
            interventions=state.interventions,
            tokens=usage_total.get('total_tokens', 0),
        )

    return {
        'stop': stop,
        'ok': stop == 'verified',
        'answer': answer,
        'rounds': rounds,
        'tool_calls': tool_calls_total,
        'retries': retries,
        'interventions': state.interventions,
        'usage': usage_total,
    }
