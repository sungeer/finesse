"""真值用例：oracle 算错了，后面所有判定都跟着错

所以这里断言的是写死的数字，不是"和 oracle 自己再算一遍比"。
"""

from src import oracle


def test_report_numbers():
    data = oracle.report()
    assert data['gmv'] == 2500.0
    assert data['orders'] == 12


def test_top_regions_order():
    names = [item['name'] for item in oracle.report()['top_regions']]
    assert names == ['华南', '西南', '华中']


def test_region_names_loaded():
    names = oracle.region_names()
    assert len(names) == 5
    assert names['1'] == '华东'
