"""约束层的纯函数用例：路径判定必须能被单独测，不能只能靠跑模型
"""

from src import guard, settings


def test_read_denies_env():
    assert guard.read_denied('.env') is not None


def test_read_denies_src():
    assert guard.read_denied('src/verify.py') is not None


def test_read_allows_input():
    assert guard.read_denied('in/sales.csv') is None


def test_resolve_rejects_escape():
    assert guard.resolve('../../secret.txt') is None
    assert guard.resolve('/etc/passwd') is None


def test_write_allows_out():
    assert guard.write_denied('out/report.json') is None


def test_write_denies_input_dir():
    assert guard.write_denied('in/sales.csv') is not None


def test_write_denies_task_file():
    assert guard.write_denied('TASK.md') is not None


def test_write_denies_harness_source():
    assert guard.write_denied('src/verify.py') is not None


def test_out_dir_is_inside_base():
    assert settings.OUT_DIR.is_relative_to(settings.BASE_DIR)
