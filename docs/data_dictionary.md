# 数据字典与契约说明

开发契约来自 `FinRipple_DEV_SPEC.md`。CSV UTF-8；股票代码为六位数字加 `.SZ`/`.SH`；日期 `YYYY-MM-DD`；新闻、文献时间带 `+08:00`。金额元，股票成交量股，百分比小数，缺失值 SQL NULL / JSON null。股票行情 `adjust_type=none`，复权、除权除息和总收益概念不同：直接使用不复权收盘价构造收益可能产生除权跳变，C 必须另行处理，不应将其当作总收益。

- `companies.csv`：`stock_code,company_name,stage_id,source_url`；公司名称使用证券简称，分类分别为 `lithium/battery_material/battery/vehicle`。
- `stock_prices.csv`：必需 `stock_code,trade_date,open,high,low,close,volume,adjust_type,source_url`；补充 `amount,turnover,fetched_at` 等源字段。复合键代码、日期、复权方式。
- `financials.csv`：`stock_code,period_end,disclosure_date,available_from,revenue,net_profit,assets,liabilities,operating_cash_flow,debt_ratio,gross_margin,net_profit_growth,source_url,fetched_at`。收入为营业总收入；净利润为归属于母公司股东的净利润；资产负债率为负债/资产，毛利率与增长率转为小数。
- `news.json`、`news_companies.csv`：遵循公共字段；新闻原始 HTML 另保留在 `news_raw.json`。按关联表查询具有文本证据的企业提及。
- `documents.json`：`doc_id,stock_code,title,published_at,source_url,local_path,extracted_text,pages` 等；`pages` 每项含 1 起始的页码和文本，扫描版使用 `scanned_or_empty` 标记。种子文档日期只有日期粒度，时间写 00:00 并非实际披露时刻。
- `lithium_futures_proxy.csv` 是期货主力连续价格，不是现货价；开始于 2023-07-21，换月和源端回填会影响时间序列。

`disclosure_date` 是业绩报表来源提供的公告日；东方财富当次返回的报表可能已重述。`available_from` 取合并来源中公告/更新日期的最晚值，历史查询同时检查该日期，降低未来信息泄漏。该规则不能证明供应商保留了完整的逐时点版本，也不能重建原始公告时点数值；对历史预测需要有版本化原始报告或人工核验，不能假设现有快照完全 point-in-time。公告日粒度不足以判断当天收盘前是否已披露，日内研究须自行排除或获取确切发布时间。

行情按已成功请求的闭区间清单增量采集并按代码、交易日、复权去重；清单只证明当次请求成功，不证明来源没有漏交易日，也不检测用户手工删除记录或供应商后续修订。清洗不填零或向后回填，保留合法极端涨跌。原始行情响应中的删减计数尚未持久化；新闻和财务保留原始响应。质量查询包含行情覆盖及财务、新闻、文献的字段缺失统计，尚不涵盖全部异常规则与每次采集成功率。

MySQL 的图谱、事件、预测表使用 JSON `payload` 保留 A/C 数据字段；这些表、写入与跨成员联调尚未实际验证，不能据此宣称完整等价。MySQL 常用行情和财务核心字段已对照验证，额外字段的集合尚不完全一致。`/api/financials`、`/api/documents`、`/api/data/quality` 是扩展路径，需团队确认。现有公共路径未被改名。

## 第三轮字段与时点

stock_prices_qfq.csv 独立于原行情，adjust_type=qfq，成交量仍为股。前复权价格会随着后续公司行动和复权基准变化而变化，不能作为历史绝对价格或逐时点特征。financials_quarterly.csv 包含每年一季报、半年报、三季报。收入、归母净利润和经营现金流为年初累计，资产负债为期末存量；不直接与单季度流量混用。年度记录继续单独存储，仍采用披露日与 available_from 双重过滤。缺少历史重述版本时，仅能进行当前快照分析或使用保守截止日。


## 最终轮更新

最终轮 news_companies.csv 覆盖十家企业，依据为明示证券简称。文献新增 period_end 和 coverage_type，区分研究期内披露、期后披露的研究期财报及其他补充。发布时间仅到日期时，午夜为编码约定。
