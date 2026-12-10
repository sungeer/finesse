"""配置：路径、模型、七层开关

.env 只放密钥和模型地址，其余都是常量。
HARNESS 是七层开关的唯一出处：关掉哪一层就改这里一个字段，别的文件不用动。
"""

import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / '.env')

LLM_KEY = os.getenv('API_KEY')
_API_BASE = os.getenv('API_BASE_URL', 'https://api.deepseek.com').rstrip('/')
LLM_URL = f'{_API_BASE}/chat/completions'
LLM_MODEL = os.getenv('MODEL', 'deepseek-flash')

IN_DIR = BASE_DIR / 'in'
OUT_DIR = BASE_DIR / 'out'
RUN_DIR = BASE_DIR / 'runs'
TASK_FILE = BASE_DIR / 'TASK.md'


@dataclass(frozen=True)
class Harness:
    """七层开关，默认全开。

    每个字段对应一层，关掉任意一个，那一层的行为就退化成"什么都不做"。
    max_rounds 是循环的唯一出口之一：要么模型自己不调工具了，要么轮次用完。
    """

    guard: bool = True            # 2 约束层：读禁 + 写白名单
    tool_args: bool = True        # 3 工具层：入参 schema 校验
    context_listing: bool = False # 4 上下文层：是否把 in/ 的文件清单内嵌进提示词
    memory: bool = True           # 5 记忆层：结果裁剪 + 历史压缩
    verify: bool = True           # 6 验证层：结构 + 与真值对账
    trace: bool = True            # 7 反馈层：JSONL 数据集
    loop_guard: bool = True       # 8 反馈层：重复调用 / 连续失败介入
    max_rounds: int = 8


HARNESS = Harness()
