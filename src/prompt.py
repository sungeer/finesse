"""上下文层：system 提示词怎么组装

两种做法，只差一个开关：

    context_listing=False  只给任务书和 in/ 这个目录名，让模型自己 read 去探
    context_listing=True   把 in/ 的文件清单直接内嵌进提示词

没有输赢，只有取舍：
    内嵌    便宜、少一轮，但清单变了就过期
    探测    永远新鲜，但多一轮调用、多一份 token

默认探测，因为输入目录的内容是 Harness 管不到的变量。
代价：多花一轮；表/文件少的时候这笔钱不划算（SQL 项目实测过这条）。
"""

from src import settings, tools


TASK_HINT = '''
项目是一个只有 read / write 两个工具的分析代理。
输入数据在 in/ 目录，产出必须写到 out/report.json。
'''

RULES = '''
硬性规则：
1. 只能调 read 和 write，不要假装有别的工具。
2. 不要猜文件名，先 read('in') 看清楚有哪些文件。
3. 金额保留 2 位小数。
4. 算不出来就说明算不出来，不要编数字。
5. 文件写完就停下，用一句话说明你写了什么。
'''


def system(listing: bool) -> str:
    """组装 system 消息

    每次调用都重新拼，不缓存 —— 拼字符串的成本可以忽略，
    而缓存会让"改了文件清单但提示词没变"变成一个很难查的 bug。
    """
    parts = [TASK_HINT.strip()]

    if listing:
        parts.append(f'输入数据文件：\n{tools.listing()}')
    else:
        parts.append(f'输入数据目录：{settings.IN_DIR.name}/（具体有哪些文件，用 read 查看）')

    parts.append(f'产出路径：{settings.OUT_DIR.name}/report.json')
    parts.append(RULES.strip())
    return '\n\n'.join(parts)
