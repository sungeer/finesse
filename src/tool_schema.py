"""工具层：给模型看的说明书 + 给 Harness 用的门禁

两件事写在一个文件里，因为它们的唯一服务对象都是同一组参数：

    TOOLS     给模型看的 JSON Schema，每一轮请求都重复计费，所以要短
    ARGS      给 Harness 用的校验规则，模型给什么都得先过这一关
    validate() 返回 (参数字典, 错误文本)，错误文本非空就回填给模型重来

区别很重要：说明书可以写得客气，门禁必须是硬的。
"""

import json

import jsonschema

# 给模型看的
READ = {
    'type': 'function',
    'function': {
        'name': 'read',
        'description': (
            '读取文件内容（带行号）或列出目录条目。'
            'path 传目录时返回条目列表，传文件时返回内容。'
            '大文件用 offset/limit 分页，从第 1 行算起。'
        ),
        'parameters': {
            'type': 'object',
            'properties': {
                'path': {'type': 'string', 'description': '相对项目根的路径，例如 in/sales.csv'},
                'offset': {'type': 'integer', 'minimum': 0, 'description': '起始行号，1 表示第一行，省略则从头'},
                'limit': {'type': 'integer', 'minimum': 0, 'description': '最多读多少行，省略则读到结尾'},
            },
            'required': ['path'],
            'additionalProperties': False,
        },
    },
}

# 给模型看的
WRITE = {
    'type': 'function',
    'function': {
        'name': 'write',
        'description': (
            '把完整内容写入 out/ 下的文件，UTF-8，自动创建目录。'
            '只能写 out/，不要试着写别的位置。'
        ),
        'parameters': {
            'type': 'object',
            'properties': {
                'path': {'type': 'string', 'description': '必须是 out/ 下的路径，例如 out/report.json'},
                'content': {'type': 'string', 'description': '文件的完整内容'},
            },
            'required': ['path', 'content'],
            'additionalProperties': False,
        },
    },
}

TOOLS = [READ, WRITE]

# jsonschema
ARGS = {
    'read': {
        'type': 'object',
        'properties': {
            'path': {'type': 'string', 'minLength': 1},
            'offset': {'type': 'integer', 'minimum': 0},
            'limit': {'type': 'integer', 'minimum': 0},
        },
        'required': ['path'],
        'additionalProperties': False,
    },
    'write': {
        'type': 'object',
        'properties': {
            'path': {'type': 'string', 'minLength': 1},
            'content': {'type': 'string'},
        },
        'required': ['path', 'content'],
        'additionalProperties': False,
    },
}


# jsonschema
def validate(name: str, arguments) -> tuple[dict, str | None]:
    """校验一次工具调用的参数

    模型给的 arguments 是 JSON 字符串，可能根本不是合法 JSON ——
    这一步要把它变成 dict，并按 ARGS 里的 schema 挡住畸形参数。
    绝不带着畸形参数进工具函数。
    """
    schema = ARGS.get(name)
    if schema is None:
        return {}, f'未知工具：{name}'

    try:
        params = json.loads(arguments or '{}')
    except ValueError as exc:
        return {}, f'参数不是合法 JSON：{exc}'

    try:
        jsonschema.validate(params, schema)
    except jsonschema.ValidationError as exc:
        return {}, f'参数不合法：{exc.message}'

    return params, None
