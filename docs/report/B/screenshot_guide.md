# 截图指南：只记录实际结果

| 实验与章节 | 命令或接口 | 应展示的真实内容 |
|---|---|---|
| 实验一/行情 | `python -m scripts.collect_data --codes 300750 --start 2023-01-01 --end 2025-12-31 --output data/sample` | 再运行时显示已覆盖区间跳过；初次统计见 `data/sample/quality_initial.json` |
| 实验一/文件 | 打开 `data/sample/financial_data.xlsx`、`stock_prices.csv` | 列名、代码、日期和真实行情，避免代码显示为科学计数法 |
| 实验一/PDF | 上传 `data/sample/pdf` 中年报至 `/api/documents/upload` | 页数、真实提取文字及哈希；报告标明来源 |
| 实验一/API | 运行 `python -m scripts.run_data_service`，访问 `/api/stocks?stock_code=300750&start_date=2025-01-02&end_date=2025-01-10` | 七条真实记录与响应结构 |
| 实验二/测试 | `python -m pytest tests/test_data.py -q` | 本地自动测试；说明其中有模拟和真实文件 |
| 实验二/采集 | `python -m scripts.collect_news`、`python -m scripts.collect_documents` | 实际采集输出；网页变化时可能不同 |
| 实验二/MySQL | `python -m scripts.setup_mysql` | 隐藏密码、真实导入和重复写入前后计数；不拍摄凭据 |
| 实验二/联调 | `python -m scripts.validate_mysql` | 文件/MySQL 核心字段对比和接口状态 |
| 实验二/质量 | 访问 `/api/data/quality`；查看 `data/sample/financial_quality.json` | 行情覆盖和缺失；注明统计范围 |

其余成员及整体实验报告仍须按课程要求补充截图；不得伪造截图或把近期新闻当作历史样本。

第三轮截图可展示 qfq_quality.json 的三阶段计数、news_history_quality.json 的年份/关联分布，以及 financial_quarterly_quality.json 的财务缺失统计。MySQL 新数据截图须在实际运行本轮导入并验证后记录。


## 最终轮更新

最终轮建议截图记录 58 篇研究期新闻分布、文献 coverage_type 及页码，并在 accept_mysql 实际成功后截取两份新版 JSON 验收结果。
