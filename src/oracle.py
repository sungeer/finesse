"""真值：Harness 自己从 in/ 重算一遍

这个文件是验证层的地基，也是模型永远看不到的部分。
它只有一份职责：算出「正确答案是什么」。至于「怎么判」，在 verify.py。

分开的理由：SQL 项目的口径字典（metrics.py）和判定逻辑（verify.py）也是两个文件。
真值来源和判定方式是两件不同的事，混在一起以后改哪边都说不清。
"""

import csv

from src import settings


ACTIVE = ('paid', 'shipped')
TOP_N = 3


def _rows(name: str) -> list:
    with open(settings.IN_DIR / name, encoding='utf-8', newline='') as fp:
        return list(csv.DictReader(fp))


def region_names() -> dict:
    """region_id → 大区名
    """
    return {row['id']: row['name'] for row in _rows('regions.csv')}


def report() -> dict:
    """按 TASK.md 的口径算出标准答案

    有效交易 = paid 或 shipped。金额用 amount，不重算。
    """
    names = region_names()
    active = [row for row in _rows('sales.csv') if row['status'] in ACTIVE]

    gmv = round(sum(float(row['amount']) for row in active), 2)

    bucket: dict = {}
    for row in active:
        name = names[row['region_id']]
        bucket[name] = round(bucket.get(name, 0.0) + float(row['amount']), 2)

    top = sorted(bucket.items(), key=lambda item: (-item[1], item[0]))[:TOP_N]

    return {
        'gmv': gmv,
        'orders': len(active),
        'top_regions': [{'name': name, 'gmv': value} for name, value in top],
    }
