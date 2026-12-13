# FinRipple 成员 B 最终验收

数据快照包含 10 家企业、不复权与前复权日线各 7,270 条、东财年度财务 30 条与季度财务 90 条、60 篇中新网新闻、15 份公告与报告及 595 条 LC0 期货代理。两套行情均为 2023-01-03 至 2025-12-31，每家 727 条。两套行情覆盖日及成交量一致，前复权清洗入口出口均为 7,270，重复、非法和 OHLCV 缺失均为零，来源结构化记录保留在 qfq_raw。成交量为股，股票代码为字符串，金额为元。前复权保留独立文件，原行情 API 口径维持不复权。

新闻含研究期 58 篇（2023 年 18、2024 年 21、2025 年 19）和近期补充 2 篇。32 篇直接提及企业、26 篇行业相关，10 家企业均有直接覆盖。证据口径为正文明示证券简称，主题为可重叠关键词标签。46 个新发现候选和历史种子合并后，本轮实抓新增 42 篇，识别重复 16 条，错误零。见 news_history_quality.json 与 news_discovery.json。

深交所、新浪公告及巨潮 PDF 共 15 份、1,727 页。本轮新增巨潮 11 份，共有研究期内披露 7 份、研究期后披露的研究期财报 6 份、其他补充 2 份。严格按披露日期计仍低于 15 份目标；全部 15 份均通过本地 SHA-256 与连续页码校验。重复跑种子脚本新增零、跳过 13 份。

| 规范编号 | 验收 |
|---|---|
| B01 | 已实测来源，记录可用入口、覆盖及限制。 |
| B02 | 真实行情、财务及历史文本均已提供快照。 |
| B03 | CSV、JSON 和 PDF 提取已验证，文献提供逐页文本。 |
| B04 | 文件 Repository 与 Flask 查询、真 PDF 上传已验证。 |
| B05 | 交付字典、来源、样例及质量报告。旧行情 HTTP 原始计数仍不可回溯。 |
| B06 | 新闻真实采集完成 58 篇；历史使用 URL 种子，近期接口一页。 |
| B07 | 公告列表与种子两种来源均已实测，研究期披露覆盖有缺口。 |
| B08 | 代码、日期、单位、缺失与去重处理已检查。季度流量为年初累计。 |
| B09 | 已核实上一轮文件证据：财务 120 条重复导入后仍为 120 条；最终新增新闻及文献待运行新验收命令。 |
| B10 | 保留查询与采集路径，本地 Flask 已测试。新快照 MySQL 模式结果待本机验收。 |
| B11 | 本地及实网测试有记录。当前联合验收脚本核对文件、MySQL 和 API；成员 C 模型接入由团队随后验证。 |

初始化只建表或补列，导入按主键批量写入，失败时回滚当前批次。已有同键行可能更新，脚本没有清库或删行步骤。数据库验收命令一次隐藏输入后执行两遍导入、完整快照公共字段对照、四个截止日和 Flask 双模式对照，输出 data/runtime/mysql_validation.json 与 integration_validation.json。旧结果文件只能证明旧快照，最新数据库结果必须有 120 条财务、60 篇新闻及 15 份文献的输入和对照证据。文献分类、原文证据等扩展信息以文件快照为准。

实际执行 pytest 14 项通过，涵盖 Mock、真实文件和 PDF、Flask 测试客户端。实际执行原站新闻正文与 PDF 下载，属网络集成；MySQL 新快照结果单独判定。方案保留 URL 和内容双去重、源记录与清洗结果、报告期与可用日期双筛选。财务缺少完整历史修订版本；日频预测应处理披露时点及复权基准。LC0 是连续期货代理，不能作现货价格。

在项目根目录运行以下命令。

```powershell
.\.venv\Scripts\Activate.ps1
python -m scripts.collect_historical_news
python -m scripts.collect_documents
python -m scripts.quality_snapshot
python -m scripts.export_snapshot
python -m pytest -q
python -m scripts.accept_mysql
python -m scripts.run_data_service
```

MySQL 服务模式先设置 `$env:DATA_MODE='mysql'`，再执行 `python -m scripts.run_data_service --prompt-mysql-password`。A、C、D 的文件和接口见 docs/data_handoff.md。联调检查包括 A 的文献证据定位、C 的复权及可用日期口径、D 的接口分页和空态，以及图谱、事件、预测持久化实际业务载荷。

## 姓名、学号待填写位置

- data_service\__init__.py
- data_service\chinanews_crawler.py
- data_service\cleaner.py
- data_service\database.py
- data_service\financial_fetcher.py
- data_service\http_client.py
- data_service\news_crawler.py
- data_service\pdf_parser.py
- data_service\quality_report.py
- data_service\report_crawler.py
- data_service\repository.py
- data_service\routes.py
- data_service\sina_announcements.py
- data_service\sina_worker.py
- data_service\stock_fetcher.py
- scripts\accept_mysql.py
- scripts\collect_announcements.py
- scripts\collect_commodity.py
- scripts\collect_data.py
- scripts\collect_documents.py
- scripts\collect_financials.py
- scripts\collect_historical_news.py
- scripts\collect_news.py
- scripts\collect_qfq.py
- scripts\export_snapshot.py
- scripts\import_data.py
- scripts\init_db.py
- scripts\quality_snapshot.py
- scripts\run_data_service.py
- scripts\setup_mysql.py
- scripts\validate_mysql.py
- tests\test_data.py


## 新数据库交付验证

在本机 MySQL 的独立 finripple_delivery_check 数据库执行 scripts.accept_mysql，建表及重复导入成功。实际计数为企业 10、行情 7270、财务 120、新闻 60、关联 56、文献 15。财务、新闻和文献公共字段与文件快照一致，四个截止日和 Flask 接口检查通过。该验证不代表已在另一台电脑执行。隔离测试数据库已在验证后清除，正式数据库未清除。
