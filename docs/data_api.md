# 成员 B 运行与接口

项目已有 `.venv` 时复用，不需要重新安装 MySQL、改变代理或关闭防火墙。规范建议 Python 3.11/3.12；当前实际运行环境为 Python 3.10.11。新环境可用 `python -m venv .venv` 创建，依赖清单为 `requirements-b.txt`，不覆盖其他成员的依赖。

```powershell
cd "你的FinRipple项目目录"
.\.venv\Scripts\Activate.ps1
python -m pytest tests/test_data.py -q
$env:DATA_DIR='data/sample'
python -m scripts.run_data_service
```

默认文件数据在 `data/sample`；当前有真实数据。常用 GET：`/api/companies?stage=battery`；`/api/stocks?stock_code=300750&start_date=2025-01-02&end_date=2025-01-10`；`/api/financials?stock_code=300750&end_date=2025-12-31`；`/api/news?keyword=汽车`；`/api/documents?stock_code=300750`；`/api/data/query?dataset=financials&end_date=2025-12-31`；`/api/data/quality`。支持 `limit`、`offset`。响应示例 `{"code":200,"message":"success","data":{"items":[],"total":0}}`；非法日期返回 400。

`POST /api/documents/upload` 使用 multipart `file`、`stock_code`，PDF 最大 10 MiB，按哈希保存及解析。`POST /api/crawl` 示例：`{"source_type":"news","keyword":"新能源","max_pages":1}`；`document` 需提供 `stock_code`，支持 `keyword`、`start_date`、`end_date`、`max_pages`（1—5），从新浪公告列表查找公开 PDF。新闻列表仅支持近期页面和一页，不支持历史搜索；结果可按日期过滤。

```powershell
python -m scripts.collect_data --codes 002460,002466,688005,300073,300750,300014,002594,000625,600104,601238 --start 2023-01-01 --end 2025-12-31 --output data/sample
python -m scripts.collect_financials
python -m scripts.collect_news
python -m scripts.collect_documents
python -m scripts.collect_announcements --code 300750 --keyword 回购 --start 2026-10-01 --end 2026-12-31 --pages 1 --limit 1
python -m scripts.collect_commodity
python -m scripts.export_snapshot
python -m scripts.quality_snapshot
```

如系统执行沙箱禁止网络或注册表访问，应在用户本机 PowerShell 运行上述命令。需要数据库时：

```powershell
python -m scripts.setup_mysql
python -m scripts.validate_mysql
```

两脚本提示输入账号和隐藏密码，仅在当前进程中使用；前者创建 `finripple` 库（若不存在）、建表、两次导入并验证幂等，后者比对文件/MySQL 并测试 MySQL 模式 API。启动数据库模式可先设置 `$env:DATA_MODE="mysql"`，然后运行 `python -m scripts.run_data_service --prompt-mysql-password` 并交互式输入凭据；避免把密码写进代码、命令历史或 Git。A 的应用工厂可 `from data_service.routes import bp` 并注册，配置 `DATA_REPOSITORY`。

文件来源与原始记录、存储及限制见 `data_source_report.md` 和 `data_dictionary.md`。网络采集数量依实际网页变化，不保证重复运行获得相同新增数量。

第三轮文件模式财务查询合并年度和季度快照，MySQL 初始化和导入脚本也已接入季度文件。行情 API 继续提供不复权序列，前复权单独交付。历史新闻可使用 /api/news?start_date=2023-01-01&end_date=2025-12-31 查询。按 stock_code 查找通过关联表直接提及的企业。数据说明见 data_handoff.md。

复现命令：python -m scripts.collect_qfq、python -m scripts.collect_financials --quarterly、python -m scripts.collect_historical_news。更新本地 MySQL 使用 python -m scripts.setup_mysql，按提示隐藏输入本机凭据；同步后执行 python -m scripts.validate_mysql。


## 最终轮更新

最终快照的数据库导入及复核可以一次执行 python -m scripts.accept_mysql，凭据从当前环境或隐藏输入读取。前复权保留独立文件。研究期新闻查询可使用 /api/news?start_date=2023-01-01&end_date=2025-12-31。
