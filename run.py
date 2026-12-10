"""入口：python run.py

读 TASK.md 当任务文本，跑一次，打印结果。
一次任务一次 run —— 不做 REPL。理由：REPL 里"一次 run"的边界由人按键决定，
trace 无法聚合，验证也没有稳定的判定点。
"""

import sys

from src import loop, settings, verify, oracle


def main() -> int:
    task = settings.TASK_FILE.read_text(encoding='utf-8')
    result = loop.run(task, settings.HARNESS)

    usage = result['usage']
    print(f'状态：{result["stop"]}    轮次：{result["rounds"]}    工具：{result["tool_calls"]}    '
          f'验证重试：{result["retries"]}    守卫介入：{result["interventions"]}    '
          f'token：{usage.get("total_tokens", 0)}')
    print('-' * 78)
    print(result['answer'] or '（模型没有给出文字结论）')
    print('-' * 78)

    if result['ok']:
        print('验证：通过')
        print(f'标准答案：{oracle.report()}')
        return 0

    check = verify.check()
    print(f'验证：不通过 —— {check["reason"]}')
    for item in check['diffs']:
        print(f'  - {item}')
    return 1


if __name__ == '__main__':
    sys.exit(main())
