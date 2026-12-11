"""反馈层之一：结构化轨迹，每轮一行 JSONL

这不是日志，是数据集：字段固定、可聚合。人看的东西走 print，机器算的东西走这里。

和日志的差别就三条：
    1. 消费方是代码（统计 token、重试次数、介入次数），不是人
    2. 字段固定，不做叙述
    3. 错误不走这里 —— 错误靠 raise 让 Python 打 traceback
"""

import datetime
import json

from src import settings


USAGE_KEYS = (
    'prompt_tokens',
    'completion_tokens',
    'total_tokens',
    'prompt_cache_hit_tokens',
    'prompt_cache_miss_tokens',
)


def record(kind: str, **fields) -> dict:
    """追加一条轨迹，返回写入的字典
    """
    now_iso = datetime.datetime.now().isoformat(timespec='seconds')
    line = {'ts': now_iso, 'kind': kind}
    line.update(fields)

    trace_filename = f'trace-{datetime.date.today().isoformat()}.jsonl'
    path = settings.RUN_DIR / trace_filename
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, 'a', encoding='utf-8') as fp:
        fp.write(json.dumps(line, ensure_ascii=False) + '\n')
    return line


def usage_delta(usage: dict) -> dict:
    """从原始 usage 抽出关心的几个计数，白名单过滤

    供应商会塞别的字段，白名单保证 JSONL 字段固定、能聚合。
    """
    return {k: usage.get(k, 0) for k in USAGE_KEYS if k in usage}


def usage_add(total: dict, usage: dict) -> dict:
    """把这一轮的用量累加进 total，原地修改并返回

    一次 run 可能调多轮模型，而 client.complete 只给单轮用量。
    """
    for key, value in usage_delta(usage).items():
        total[key] = total.get(key, 0) + value
    return total
