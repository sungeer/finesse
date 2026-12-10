# 任务：生成区域销售汇总

`in/` 目录下有原始数据。算出下面三个指标，写到 `out/report.json`。

## 口径

- **有效交易**：`status` 为 `paid` 或 `shipped` 的销售记录。`refunded`、`pending`、`deleted` 都不算。
- **gmv**：有效交易的 `amount` 合计，保留 2 位小数。
- **orders**：有效交易的记录条数。
- **top_regions**：有效交易的 `amount` 按 `in/regions.csv` 的 `name`（大区名）分组汇总，
  降序取前 3 名。gmv 相同时按名称升序。

金额以 `sales.csv` 的 `amount` 列为准，不要自己用别的列重算。

## 输出

`out/report.json`，UTF-8，格式必须是这样：

```json
{
  "gmv": 9999.9,
  "orders": 42,
  "top_regions": [
    {"name": "某某区", "gmv": 888.8},
    {"name": "某某区2", "gmv": 777.7},
    {"name": "某某区3", "gmv": 666.6}
  ]
}
```

上面的数字和名字都是格式占位符，与真实数据无关，不要照抄。

只写这三个字段，不要加别的。
