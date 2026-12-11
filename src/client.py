"""模型调用：一次 requests.post，不包客户端类

只有一件事：把 messages + tools 发出去，拿回 (message, usage)。
没有 Session 持有者、没有重试装饰器 —— 出问题就让异常冒到入口。
"""

import requests

from src import settings


# requests 连接超时和读取超时（秒）
TIMEOUT = (5.0, 30.0)


def complete(messages: list, tools: list | None = None) -> tuple[dict, dict]:
    """单次调用，返回 (message, usage)

    只做一处边界检查：取不到 message 就抛。不逐字段校验 ——
    那既挡不住真正的问题（200 + 畸形响应体），又会把合法响应拒掉。
    """
    if not settings.LLM_KEY:
        raise RuntimeError('API_KEY 未配置，检查 new/.env')

    headers = {
        'Authorization': f'Bearer {settings.LLM_KEY}',
        'Content-Type': 'application/json',
    }
    payload = {
        'model': settings.LLM_MODEL,
        'messages': messages,
        'stream': False,
        'thinking': {
            'type': 'disabled'
        },
        'tool_choice': 'auto',
    }
    if tools:
        payload['tools'] = tools

    response = requests.post(
        settings.LLM_URL,
        headers=headers,
        json=payload,
        timeout=TIMEOUT
    )
    response.raise_for_status()
    data = response.json()

    try:
        message = data['choices'][0]['message']
    except (KeyError, IndexError, TypeError) as exc:
        raise RuntimeError(f'unexpected response: {str(data)[:200]}') from exc

    return message, data.get('usage') or {}
