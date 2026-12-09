# 成员 C · 实验一（V1）报告素材

> 数据口径与依据见 `docs/data_handoff.md`、`docs/data_dictionary.md`；接口样例见 `docs/contracts/indicators_example.json`。
> 本文件只记录已实际执行并验证的结果，未执行项在文末单列。

## 1. 模块与职责

| 文件 | 职责 |
|---|---|
| `analysis/indicators.py` | 日收益率、5 日累计收益率、MA5/MA20、20 日波动率、成交量变化率；相关系数矩阵、收益率分布、收益/波动散点 |
| `analysis/features.py` | 按复权口径加载行情；财务原始指标；全量企业横截面标准化画像 |
| `analysis/routes.py` | `GET /api/indicators`、`GET /api/statistics` |
| `analysis/errors.py` | 数据源不可用异常，供路由转 502 |

## 2. 指标公式

设收盘价 `C_t`（前复权），日收益率 `r_t`：

| 指标 | 公式 | 窗口/缺失规则 |
|---|---|---|
| 日收益率 | `r_t = C_t / C_{t-1} - 1` | `C_{t-1}` 为 0 或缺失时输出 null |
| 5 日累计收益率 | `C_t / C_{t-5} - 1` | 不足 5 个交易日输出 null |
| MA5 / MA20 | `mean(C_{t-4..t})` / `mean(C_{t-19..t})` | 窗口不足输出 null，不填充 |
| 20 日波动率 | `std(r_{t-19..t}, ddof=1)` | 不足 20 个收益率输出 null |
| 成交量变化率 | `V_t / V_{t-1} - 1` | `V_{t-1}` 为 0 或缺失时输出 null |

- 收益率一律小数（0.05 = 5%），后端不转百分数，前端按 `unit` 换算。
- 输出统一保留 6 位小数，相关系数 4 位；NaN/Infinity 一律转 null。

## 3. 复权口径（关键决策）

- **收益类计算使用前复权** `data/sample/stock_prices_qfq.csv`，依据 `docs/data_handoff.md`：「前复权应显式读取 stock_prices_qfq.csv」。
- **展示名义价格使用不复权** `get_stock_prices()`，响应以 `adjust_type` 字段标明口径。
- 局限：前复权基准随未来公司行动变化，MA 与价格水平不是严格 point-in-time 特征，须写入局限性。

## 4. 财务指标口径

- 负债率、毛利率、净利润同比增速直接取数据快照中已算好的字段，**不重算**，避免与成员 B 的口径分叉。
- 原始值经 `financial_indicators()` 输出；`/api/statistics` 的 `profiles` 同时给出 `metrics`（z 值）与 `values`（原始值）。
- **时点约束**：`available_from` 约为披露日 + 1 年（数据字典说明这是保守可用日）。因此 2023–2024 训练期内几乎取不到财务记录，财务指标**不进入历史训练特征**，只做当期截面画像。
- `net_profit_growth` 为财报披露的同比增速，非环比。

## 5. 统计口径

- 相关系数：Pearson，按交易日对齐后计算，最小重叠样本 2；样本不足输出 null。
- 收益率分布：仅统计请求区间内的交易日（内部向前预热 45 个自然日计算，但输出已裁剪）。
- 财务画像：z 值基准固定为**全量企业**最新一期横截面，因此同一公司在任意筛选条件下数值一致；横截面不足 2 家时 z 值为 null 并返回 `profile_warning=insufficient_cross_section`，不输出 0.0。
- 画像质量提示共三种：`no_financials_available_at_as_of`（该时点无可用财报）、`insufficient_cross_section`（横截面不足）、`partial_metrics`（个别公司缺个别指标）。
- **口径差异**：不传 `end_date` 取最新快照，画像报告期可能晚于行情区间；传 `end_date` 则严格按该时点可用财报。同一页面是否传日期会得到不同画像，前端须标明当前口径。

## 6. 测试与验证（实际执行）

```
python -m pytest tests -q   →  47 passed in 7.34s
```

（本文件初版抓取于提交 `5d4cc7d`，当时为 40 项；加入 V2 的 7 项机器学习测试后共 47 项，其中 `tests/test_analysis.py` 26 项，覆盖：公式正确性、窗口不足、零价、空输入、缺列、多股票排序、qfq 优先、qfq 缺失 502、MySQL 502、参数校验、预热裁剪、统计区间裁剪、响应形状一致性、画像全量基准、时点可用性、空统计、缺财务/部分缺指标两类 warning，以及机器学习流程、防泄漏切分、依赖缺失降级等。

真实快照自检（`data/sample`，10 家企业 7270 条前复权日线）：

| 检查项 | 实际输出 |
|---|---|
| `/api/indicators?stock_code=300750` | 200，727 条，`adjust_type=qfq` |
| `unit` 字段 | 含 `ma5/ma20=元(前复权)` 共 7 项 |
| `/api/statistics` 区间 2025-01-02~2025-12-31 | `distributions` 长度 243（= 区间交易日数） |
| `window` | `{"start":"2025-01-02","end":"2025-12-31"}` |
| `profiles` | 含 `period_end`、`metrics`(z)、`values`(原始值) |
| `DATA_MODE=mysql` 时 `/api/indicators` | 502 + 「MySQL 模式暂无前复权数据源…」 |

## 7. 截图清单（实验一至少 8 张，C 负责其中 4 类图的数据侧）

1. 折线图：`/api/indicators` 某股票的日收益率与 MA20；
2. 热力图：`/api/statistics` 的 10×10 相关系数矩阵；
3. 箱线图：各股票收益率分布（`distributions`）；
4. 散点图：收益/波动散点（`scatter`）；
5. 雷达图：标准化财务画像（`profiles.metrics`）；
6. 接口调用与响应截图（含 `unit`、`window`、`profile_warning`）；
7. `pytest` 通过截图（38 passed）；
8. MySQL 模式下 502 提示截图（说明已显式处理，非漏洞）。

## 8. 局限与未完成项

- 前复权价格水平非 point-in-time，均线类特征须在报告中注明；
- 财务时点口径导致训练期缺少财务特征，V2 的 `enhanced` 特征覆盖不足；
- MySQL 模式暂无前复权数据源，C 返回 502；已提交契约变更提案 `docs/contracts/qfq_query_proposal.json`；
- **未执行**：V2 机器学习（C05–C12）尚未开始，故本文件不含模型指标、样本量与评估结果；
- **未执行**：跨成员联调（D 的前端消费）尚未进行，接口字段以契约样例为准。

## 9. 依赖建议（需成员 A 汇总，C 不自行修改 requirements.txt）

```
scikit-learn>=1.3,<2
joblib>=1.3,<2
```
