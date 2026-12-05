# 成员 B 实际验证记录

日期：2026-12-05；项目 `.venv`，Python 3.10.11。沙箱内网络返回 10013；获准沙箱外访问后运行。首次东方财富批量行情请求连接中断，改用经实际验证的新浪行情，系统代理和防火墙未修改。

- `python -m scripts.collect_data ...`：10 家 2023—2025 年行情 7,270 条；随后区间重复运行请求 0 次、跳过 10 家。质量统计入口为采集函数返回的已清洗记录，非源端原始计数。
- `python -m scripts.collect_financials`：年度报表 30 条；首次有 2 家因分页保护失败，限制研究日期重试后 10 家成功。
- `python -m scripts.collect_news`：中新网公开财经页面 2 篇，0 条企业关联。网站 robots 允许对应路径；随后重复运行新增 0、识别重复 2。
- `python -m scripts.collect_documents`：宁德时代年报 229 页、比亚迪年报摘要 6 页，均有文本；两个公开种子 PDF 成功下载，深交所静态域 robots 为 404。
- `python -m scripts.collect_announcements --code 300750 --keyword 回购 --start 2026-10-01 --end 2026-12-31 --pages 1 --limit 1`：实际取得 1 份公告；后续 Flask 接口调用识别 1 条重复并新增 1 份。
- `python -m scripts.collect_commodity`：595 条碳酸锂期货主力连续代理数据，2023-07-21 至 2025-12-31；不代表现货价格。
- `python -m scripts.setup_mysql`：创建表并导入 10 家企业、7,270 行情、30 财务、2 新闻、4 文献；两次导入后数量不变。结果 `data/runtime/mysql_validation.json`。
- `python -m scripts.validate_mysql`：7 条行情核心字段文件/MySQL 一致，截至 2025-12-31 财务各 1 条且报告期和公告日一致；数据库模式六个 GET 接口 200、非法日期 400。结果 `data/runtime/integration_validation.json`。
- `python -m pytest tests/test_data.py -q`：11 passed，含本地 Mock、真实快照及真实 PDF 上传测试。不是所有测试都进行了联网请求。
- Excel 写出在沙箱内被 Windows 注册表权限拒绝，沙箱外成功；`python -m scripts.export_snapshot` 完成。

尚未验证 Python 3.11/3.12、A/C/D 跨模块联调、图谱/事件/预测表实际数据，亦未验证全市场公告搜索覆盖和历史新闻覆盖。财报当前值不具完整的历史版本证明。

第三轮实际验证：前复权 7,270 条、季度财务 90 条、中新网历史正文 16 篇。新浪公告限制五页查询新增 0。pytest 13 项通过，新增测试覆盖同股成交证据缺口、时间扩展及单企业模拟断网后的恢复。quality_snapshot 输出 7,270 条主行情、120 条财务、18 篇新闻及 4 份文献。本轮尚未使用安全凭据验证 MySQL 新数据；断网恢复测试使用 Mock。


## 最终轮更新

最终轮 pytest 14 项全部通过。实网新闻新增 42、重复 16、错误零，PDF 新增 11；二次 PDF 种子运行新增零、已存在 13。15 份 PDF 通过文件哈希和逐页页码核验。

现有数据库结果文件已确认财务 120 条、新闻 18 篇、文献 4 份重复导入计数稳定，宁德时代历史截止日财务查询为 7 条。最终快照新增新闻和文献尚需新版结果文件。
