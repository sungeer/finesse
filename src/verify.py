"""验证层：Harness 独立判定，模型看不到判定细节

两道检查，顺序固定（结构不过就不用比数值）：

    1. jsonschema  结构对不对：字段齐、类型对
    2. 对账        数与 oracle 一致吗

判定结果里的 diffs 会回填给模型，但**只说哪里不一致，不说正确值**。
给了正确值等于替模型做题，它学不会自己算 —— 那是这一层最容易被做废的地方。

这也是为什么验证不走工具：如果验证是一个工具，模型能看到判定逻辑，
甚至能调它试探答案。验证必须是 Harness 的私事。
"""

import json

import jsonschema

from src import oracle, settings


SCHEMA = {
    'type': 'object',
    'properties': {
        'gmv': {'type': 'number'},
        'orders': {'type': 'integer'},
        'top_regions': {
            'type': 'array',
            'items': {
                'type': 'object',
                'properties': {
                    'name': {'type': 'string'},
                    'gmv': {'type': 'number'},
                },
                'required': ['name', 'gmv'],
            },
        },
    },
    'required': ['gmv', 'orders', 'top_regions'],
}


def artifact() -> tuple[dict | None, str | None]:
    """读产出文件并解析成字典

    返回 (数据, 错误文本)。文件不存在、不是 JSON、不是对象都算错。
    """
    path = settings.OUT_DIR / 'report.json'
    if not path.exists():
        return None, 'out/report.json 不存在'

    try:
        data = json.loads(path.read_text(encoding='utf-8'))
    except ValueError as exc:
        return None, f'out/report.json 不是合法 JSON：{exc}'

    if not isinstance(data, dict):
        return None, 'out/report.json 顶层必须是对象'
    return data, None


def check() -> dict:
    """跑一遍验证，返回 {'ok': bool, 'reason': str, 'diffs': list}
    """
    data, error = artifact()
    if error:
        return {'ok': False, 'reason': error, 'diffs': []}

    try:
        jsonschema.validate(data, SCHEMA)
    except jsonschema.ValidationError as exc:
        return {'ok': False, 'reason': f'结构不对：{exc.message}', 'diffs': []}

    diffs = _compare(data, oracle.report())
    if diffs:
        return {'ok': False, 'reason': '数值与口径不一致', 'diffs': diffs}
    return {'ok': True, 'reason': '通过', 'diffs': []}


def _compare(got: dict, want: dict) -> list:
    """数与数比，区域列表逐项比位置和值

    只比 oracle 关心的字段：多写的字段不管，少写或写错才报。
    这和 SQL 项目里「宽形状严数值」是同一条取舍 —— 宁可放过多余的，
    不要误杀正确的。
    """
    diffs = []

    if round(float(got['gmv']), 2) != round(float(want['gmv']), 2):
        diffs.append(f'gmv 不一致（你写的是 {got["gmv"]}）')

    if int(got['orders']) != int(want['orders']):
        diffs.append(f'orders 不一致（你写的是 {got["orders"]}）')

    got_top = got['top_regions']
    if len(got_top) != len(want['top_regions']):
        diffs.append(f'top_regions 应该有 {len(want["top_regions"])} 项，你写了 {len(got_top)} 项')
        return diffs

    for index, (mine, theirs) in enumerate(zip(got_top, want['top_regions']), start=1):
        if mine['name'] != theirs['name']:
            diffs.append(f'top_regions 第 {index} 名的区域不对（你写的是 {mine["name"]}）')
        elif round(float(mine['gmv']), 2) != round(float(theirs['gmv']), 2):
            diffs.append(f'top_regions 第 {index} 名（{mine["name"]}）的 gmv 不一致（你写的是 {mine["gmv"]}）')

    return diffs
