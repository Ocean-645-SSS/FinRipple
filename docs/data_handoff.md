# 成员 B 数据交付

| 对象 | 文件（均在 data/sample） | 用法与限制 |
|---|---|---|
| A | companies.csv、news.json、news_companies.csv、documents.json、pdf/、lithium_futures_proxy.csv | 企业分类不推导供应合同。按新闻 published_at 筛选 2023—2025 年，按 association_type 和证据筛选；文献按 published_at 区分研究期。期货单位元/吨，连续合约可能有换月跳变。 |
| C | stock_prices.csv、stock_prices_qfq.csv、financials.csv、financials_quarterly.csv、news.json、lithium_futures_proxy.csv | 行情代码含交易所、日期 ISO、成交量股和金额元。前复权为当前基准快照，不能直接视为历史决策时点可见的价格。同比、毛利率和负债率为小数。财务利润、收入及经营现金流按年初累计理解，资产和负债为期末存量。 |
| D | data_quality.json、qfq_quality.json、news_history_quality.json、financial_quarterly_quality.json | 文件查询、MySQL 启动及 JSON 请求响应见 docs/data_api.md。GET /api/data/quality 提供主快照质量统计，独立前复权和新闻专题统计见相应文件。 |

历史新闻以正文明示的证券简称作为企业证据。主题是关键词命中，可能重叠，不能当作人工确认的事件类型。文章日期使用原站所示北京时间，采集时间另存。原文 HTML 保存在 news_history_raw.json。前复权原始记录是 AKShare 返回的逐股结构化结果，位于 qfq_raw/，并非新浪原始 HTTP 字节。

调用 FileRepository.get_stock_prices 获取原不复权行情。前复权应显式读取 stock_prices_qfq.csv，避免同一证券同日混用两种价格。FileRepository.get_financials(codes, as_of_date) 合并两份财务文件并按披露和可用日期过滤。未知披露日或无法核实的历史重述版本不应用于回测。来源更新日是保守下限，不能代替完整版本档案。


## 最终轮更新

最终文件快照有 58 篇研究期新闻、2 篇近期补充和 15 份文献，其中 7 份在研究期内披露。表结构和 API 保持原口径，文献分类及证据以文件为准。数据库最新验证见 docs/report/B/final_acceptance.md。
