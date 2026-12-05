# FinRipple——产业链金融风险传导分析及预测系统

本项目服务于《Python 与金融数据挖掘》实验一（V1.0）与实验二（V2.0），聚焦新能源汽车产业链（锂矿/锂盐 → 电池材料 → 动力电池 → 整车制造）的 10 家 A 股上市企业。开发规范与公共数据/API 契约见 [FinRipple_DEV_SPEC.md](FinRipple_DEV_SPEC.md)。

当前仓库已完成 **成员 A（Flask 应用架构、知识图谱、风险传导引擎、事件抽取与系统集成）** 与 **成员 B（数据采集、清洗、文件与 MySQL 数据服务）** 的全部核心功能及联调验证，并已在 `app.py` 中预留成员 C（`analysis.routes.bp`）与成员 D（`web.routes.bp`）的自动注册入口。

## 1. 环境准备

建议使用 Python 3.11+（支持 3.10–3.13），在项目根目录执行：

```bash
python3 -m venv .venv
source .venv/bin/activate          # Windows PowerShell: .\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python -m pytest -v
```

可选：复制 `.env.example` 为 `.env` 配置 `DATA_MODE`、MySQL 或大模型 API 参数（禁止将 `.env` 或真实密钥提交到仓库）。

## 2. 统一启动方式（成员 A 应用工厂）

### V1 文件模式（默认，无需数据库与 API Key）

```bash
python app.py
```

默认监听 `http://127.0.0.1:5000`，可直接访问：
- `GET /api/health`：查看运行模式、已注册模块与 LLM 配置状态
- `GET /api/graph`：获取新能源汽车产业链知识图谱（14 节点、22 边、3 种情景）
- `POST /api/simulate`：执行风险传导情景模拟（`cost_increase` / `supply_shortage` / `demand_drop`）
- `GET /api/events`、`POST /api/events/analyze`、`GET /api/events/features`：历史事件查询、在线 LLM / 离线规则事件抽取与历史事件特征汇总
- `GET /api/companies`、`GET /api/stocks`、`GET /api/financials`、`GET /api/news`、`GET /api/documents`、`POST /api/documents/upload`、`POST /api/crawl`、`GET /api/data/query`、`GET /api/data/quality`（成员 B 数据服务接口）

接口请求/响应 JSON 样例位于 `docs/contracts/`，供成员 C、D 直接联调。

### V2 MySQL 模式

启动本地 MySQL 8 并按成员 B 的脚本完成初始化与导入后（`scripts/import_data.py` 已自动导入 `graph_nodes`、`relations`、`events`）：

```bash
python -m scripts.accept_mysql
DATA_MODE=mysql python app.py
```

## 3. 成员 B 数据服务独立说明

复制项目时请保留 `data/sample` 下的真实 CSV、JSON 与 PDF 快照，`.venv` 需在各自环境重新创建。数据来源、字段字典及独立调试方式见：
- `docs/data_handoff.md`：各成员数据字段、来源与使用限制
- `docs/data_api.md`：成员 B 查询、爬虫、上传及 MySQL 验证命令
- `docs/data_source_report.md`、`docs/data_dictionary.md`：数据源报告与数据字典
- `docs/report/A/report_materials.md`：成员 A 架构、图谱、算法、敏感性分析与测试报告素材
- `docs/report/B/final_acceptance.md`：成员 B 验收记录
