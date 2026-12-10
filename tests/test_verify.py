"""验证层的用例：结构、数值、宽容度

重点看最后一个：多写的字段不该被判错。
「宽形状严数值」是这一层唯一容易做反的地方 —— 严格过头会误杀正确答案。
"""

import json

from src import oracle, settings, verify


def _write(tmp_path, monkeypatch, payload) -> None:
    monkeypatch.setattr(settings, 'OUT_DIR', tmp_path)
    text = payload if isinstance(payload, str) else json.dumps(payload, ensure_ascii=False)
    (tmp_path / 'report.json').write_text(text, encoding='utf-8')


def test_missing_artifact_fails(tmp_path, monkeypatch):
    monkeypatch.setattr(settings, 'OUT_DIR', tmp_path)
    result = verify.check()
    assert not result['ok']
    assert '不存在' in result['reason']


def test_broken_json_fails(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, '{not json')
    result = verify.check()
    assert not result['ok']
    assert 'JSON' in result['reason']


def test_correct_artifact_passes(tmp_path, monkeypatch):
    _write(tmp_path, monkeypatch, oracle.report())
    result = verify.check()
    assert result['ok']


def test_wrong_number_is_reported_without_leaking_answer(tmp_path, monkeypatch):
    payload = oracle.report()
    payload['gmv'] = 1.0
    _write(tmp_path, monkeypatch, payload)

    result = verify.check()
    assert not result['ok']
    assert any('gmv' in item for item in result['diffs'])
    # 只报"你写的值"，不出现正确值
    assert str(oracle.report()['gmv']) not in ' '.join(result['diffs'])


def test_extra_fields_are_tolerated(tmp_path, monkeypatch):
    payload = oracle.report()
    payload['note'] = '多写一个字段'
    _write(tmp_path, monkeypatch, payload)
    assert verify.check()['ok']


def test_wrong_ranking_order_fails(tmp_path, monkeypatch):
    payload = oracle.report()
    payload['top_regions'] = list(reversed(payload['top_regions']))
    _write(tmp_path, monkeypatch, payload)

    result = verify.check()
    assert not result['ok']
