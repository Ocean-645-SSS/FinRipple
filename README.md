# FinRipple 成员 B 数据服务

本目录提供新能源汽车产业链数据采集、文件查询、MySQL 存储和 Flask 数据接口。开发规范与团队接口见 FinRipple_DEV_SPEC.md。当前是成员 B 独立模块，完整系统入口及其他成员业务需团队集成。

## 环境准备

建议使用 Python 3.11 或 3.12，安装 MySQL 8。当前快照实际测试使用 Python 3.10。请在项目根目录执行。

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements-b.txt
python -m pytest -q
```

复制项目时保留 data/sample 下的 CSV、JSON 和 PDF，.venv 需要在各自电脑重新创建。data/sample 为真实数据快照，数据来源和时点限制见 docs/data_source_report.md 和 docs/data_dictionary.md。

## 文件模式

```powershell
$env:DATA_DIR = 'data/sample'
python -m scripts.run_data_service
```

浏览器访问 http://127.0.0.1:5000/api/companies，或访问 /api/stocks?stock_code=300750&start_date=2025-01-02&end_date=2025-01-10。默认使用不复权行情，前复权快照为 data/sample/stock_prices_qfq.csv。

## MySQL 模式

启动 MySQL 后，在项目根目录运行以下命令。账号必须具有目标数据库的建库、建表和写入权限；按提示输入本机账号及密码，密码不会写入项目配置文件。

```powershell
python -m scripts.accept_mysql
$env:DATA_MODE = 'mysql'
python -m scripts.run_data_service --prompt-mysql-password
```

默认数据库名为 finripple。可通过 MYSQL_HOST、MYSQL_PORT、MYSQL_USER、MYSQL_PASSWORD 和 MYSQL_DATABASE 环境变量配置。初始化使用 CREATE IF NOT EXISTS，批量导入按唯一键更新，因此已有同键记录可能被快照更新。验收结果写在 data/runtime/。

## 数据与接口

股票 CSV、财务 CSV、新闻 JSON、文献 JSON 和 PDF 位于 data/sample。docs/data_handoff.md 提供各成员的字段、来源与限制，docs/data_api.md 提供查询、采集和上传接口，docs/report/B/final_acceptance.md 记录验收与待填写的姓名学号。新闻和公告历史覆盖有限，财务来源未提供完整逐时点修订历史。
