# FinRipple（金融蝴蝶效应）项目开发文档

版本：v0.1（小组讨论及开发基线）  
适用对象：四位开发成员及其 AI 编程助手（Codex、Claude Code 等）  
人员分工：A/B/C/D 为暂定角色，尚未绑定具体成员。

## 1. 项目背景与目标

本项目服务于《Python 与金融数据挖掘》两份实验报告。最终交付可运行程序、代码压缩包及实验报告，不需要答辩。采用同一代码库递进开发两个版本，不另建两套系统。

项目研究新能源汽车产业链中的金融风险传导：当碳酸锂价格上涨、动力电池供应收缩或整车需求下降时，哪些产业环节及相关上市企业可能受到影响？如何沿上下游关系计算假设情景下的冲击敞口？历史行情及可获得的事件信息是否有助于预测企业未来市场风险？

系统包含三种相互关联但不同性质的结果：

- **知识图谱**：展示有公开资料支持的产业环节依赖关系及企业所属环节，不凭空认定企业间存在直接供应合同。
- **风险模拟**：用户设置冲击源、方向、幅度，系统计算假设系数下的传播路径和敞口指数；这不是实际成本、收益率或风险概率。
- **机器学习**：基于真实历史数据进行分类、回归和聚类，并在时间隔离的测试集上评估；不把任意模拟情景当作真实历史观测。

建议初始范围：一条新能源汽车产业链、10–20 家 A 股上市企业、2023-01-01 至 2025-12-31 的历史行情（可在数据验证后调整）、100–300 篇新闻/公告为目标而非硬性门槛。研究环节包括锂矿/锂盐、电池材料、动力电池、整车制造。候选企业：赣锋锂业、天齐锂业、容百科技、当升科技、宁德时代、亿纬锂能、比亚迪、长安汽车、上汽集团、广汽集团。企业名单、环节归属、数据覆盖范围由 A、B 联合核实后冻结。

## 2. 实验要求与交付边界

依据教师《2026年秋Python与金融数据挖掘——实验报告册定稿》，实验一第 2–4 页、实验二第 5–7 页：

| 要求 | V1 / 实验一 | V2 / 实验二 |
|---|---|---|
| 金融问题、前后端交互、多种控件 | 必须 | 必须 |
| 数据获取 | 获取金融数据或金融文献 | 从指定网站爬取不同类型金融数据 |
| 数据处理 | 文件读取、分析、模块化函数 | 数据清洗、分析、数据库查询 |
| 持久化 | 多种文件格式 | MySQL |
| 图形 | 至少8类，本项目计划10类 | 展示采集、查询及模型结果 |
| 算法 | 风险模拟、统计分析 | 至少3类机器学习：分类、回归、聚类 |
| 运行截图 | 至少8张 | 至少10张 |
| 代码注释 | 模块注释含个人信息、函数功能注释、行注释 | 同左 |
| 提交 | 小组序号_报告1.rar | 小组序号_报告2.rar |

每份报告独立记录四人工作量（共8分），包含问题描述、设计思路、代码、运行结果、实验收获及全员签名；组长统一上传代码。建议使用 Git 标签 `v1.0-experiment1` 和 `v2.0-experiment2` 保存独立可运行版本。

V1 必须支持从本地真实 CSV/JSON/PDF 读取数据，V2 必须支持实际联网爬取、清洗写入 MySQL，并从 MySQL 查询数据供模型使用。V2 同时保留离线分析模式，不能用离线模式代替必做的爬虫和数据库功能。

## 3. 技术栈与架构

- Python 3.11 或 3.12（建议统一 3.12，待依赖验证）；Flask + Blueprint；HTML/CSS/原生 JavaScript + ECharts（JS 文件本地保存，避免 CDN 不可用）。
- 数据：Requests、BeautifulSoup、AKShare、Pandas、NumPy、pdfplumber、PyMySQL、MySQL 8.x。
- 图与文本：NetworkX、Jieba、SnowNLP（可选基线）、LLM API（可选在线增强，缓存已验证的抽取结果）。
- 算法：Scikit-learn、joblib；导出：CSV、Excel（openpyxl）、JSON、PNG。
- 不需要 GPU，不自行训练大模型，不引入 Redis、MQ、Neo4j、微服务、复杂登录系统。

```mermaid
flowchart TD
  U[Web 控件与 ECharts / D] --> F[Flask Blueprint / A 统一入口]
  F --> B[数据采集与查询 / B]
  B --> S[(V1 文件 / V2 MySQL)]
  S --> A[产业链图谱与事件分析 / A]
  S --> C[金融指标与机器学习 / C]
  A --> C
  A --> F
  C --> F
  F --> U
  F --> E[文件导出 / D]
```

主流程：用户选择公司/日期/数据源 → B 获取并清洗数据 → A 构建图谱并抽取事件、计算情景风险 → C 计算指标及训练/预测 → D 展示结果并导出。A 和 C 均通过 B 提供的数据访问层读数据，禁止各模块重复实现爬虫或直接访问其他成员的私有实现。

## 4. 仓库目录与代码所有权

```text
FinRipple/
  app.py                    # A：应用工厂、Blueprint注册
  config.py                 # A：环境配置
  requirements.txt          # A汇总，各成员提出依赖
  .env.example              # A：配置模板，无真实密钥
  .gitignore                # A
  README.md                 # A汇总，所有成员补充
  risk/                     # A
    __init__.py
    graph_builder.py
    risk_engine.py
    event_analyzer.py
    routes.py
  data_service/             # B
    __init__.py
    stock_fetcher.py
    news_crawler.py
    report_crawler.py
    cleaner.py
    repository.py
    database.py
    schema.sql
    routes.py
  analysis/                 # C
    __init__.py
    indicators.py
    features.py
    classification.py
    regression.py
    clustering.py
    evaluation.py
    routes.py
  web/                      # D
    __init__.py
    routes.py
    exporter.py
  templates/                # D
  static/css/               # D
  static/js/                # D
  static/vendor/            # D：第三方前端库及许可证
  data/sample/              # B维护真实数据快照，A维护图谱与事件文件
  data/runtime/             # 本地运行时数据，不提交敏感内容
  models/                   # C：模型与元数据
  results/                  # 各模块输出，按模块子目录存放
  tests/test_risk.py         # A
  tests/test_data.py         # B
  tests/test_analysis.py     # C
  tests/test_web.py          # D
  docs/DEV_SPEC.md           # 本文档
  docs/contracts/            # 接口示例，接口负责人维护
  docs/report/A/             # A报告素材
  docs/report/B/             # B报告素材
  docs/report/C/             # C报告素材
  docs/report/D/             # D报告素材
```

所有模块可独立导入，不允许在 import 时自动联网、连接数据库或训练模型。`app.py` 使用 `create_app()` 注册 `/api/` 下各模块路由；运行方式统一为 `python app.py`，默认本地端口 5000。V1 文件模式默认可启动；V2 使用 `DATA_MODE=mysql`。配置项建议：`DATA_MODE`、`MYSQL_HOST`、`MYSQL_PORT`、`MYSQL_USER`、`MYSQL_PASSWORD`、`MYSQL_DATABASE`、`LLM_BASE_URL`、`LLM_API_KEY`、`LLM_MODEL`。

## 5. 公共数据契约（四人共同遵守）

所有 CSV 使用 UTF-8；股票代码必须作为字符串（保留前导零），统一 `000001.SZ` / `600000.SH` 格式；日期为 `YYYY-MM-DD`，时间为带时区的 ISO 8601，A股统一 Asia/Shanghai。收益率使用小数（0.05 = 5%）；前端展示时转换为百分数。缺失值用 JSON null / SQL NULL，不使用 NaN、空字符串或 0 冒充缺失。金额统一人民币元，成交量统一股（源数据转换必须记录）。行情统一使用经确认的复权口径并记录；历史预测优先采用截至当时可得的复权收益，避免未来复权信息泄漏。所有文件均注明真实/测试/模拟来源。

| 数据集（文件 / MySQL表） | 必需字段 | 主键/约束 | 负责人 |
|---|---|---|---|
| companies.csv / companies | stock_code, company_name, stage_id, source_url | stock_code | B，A协助核验 |
| stock_prices.csv / stock_prices | stock_code, trade_date, open, high, low, close, volume, adjust_type, source_url | stock_code + trade_date + adjust_type | B |
| financials.csv / financials | stock_code, period_end, disclosure_date, revenue, net_profit, assets, liabilities, operating_cash_flow, source_url | stock_code + period_end + disclosure_date | B |
| news.json / news | news_id, title, content, published_at, source_url, fetched_at | news_id，URL去重 | B |
| news_companies.csv / news_companies | news_id, stock_code | news_id + stock_code | B |
| documents.json / documents | doc_id, stock_code, title, published_at, source_url, local_path, extracted_text | doc_id | B |
| graph_nodes.json / graph_nodes | node_id, label, node_type, stage_id | node_id | A |
| relations.json / relations | edge_id, source, target, relation_type, weight, weight_type, direction, evidence_url, evidence_text, effective_from | edge_id | A，B负责入库 |
| events.json / events | event_id, news_id, published_at, event_type, source_node, direction, shock_magnitude, magnitude_type, evidence_text, evidence_url, review_status | event_id | A，B负责入库 |
| predictions / predictions | run_id, stock_code, as_of_date, model_type, prediction, model_version | run_id + stock_code + as_of_date + model_type | C，B负责入库 |

节点 ID 示例：`stage:lithium`、`stage:battery_material`、`stage:battery`、`stage:vehicle`、`company:300750.SZ`。`node_type` 为 stage/company；环节依赖边和企业归属边必须区分。只有有方向的风险传导边参与传播计算；企业归属只用于映射和展示，不自动推导出真实供应合同。A、B 在联调前确认实际数据字典及样例文件。

关系记录示例（纯测试数据，权重未校准）：

```json
{
  "edge_id": "e1", "source": "stage:lithium", "target": "stage:battery_material",
  "relation_type": "cost_dependency", "weight": 0.6, "weight_type": "assumed",
  "direction": 1, "evidence_url": null, "evidence_text": null, "effective_from": null
}
```

`direction` 为 +1（同向）或 -1（反向）；`weight` 范围 [0,1]；`weight_type` 为 assumed 或 estimated。缺失历史有效日期的边仅用于当前假设模拟，不允许进入历史预测特征。`shock_magnitude` 若新闻未给出可核验数值则为 null；禁止 AI 虚构数值或发布时间。

### 数据访问层（B实现，A/C使用）

统一 `Repository` 接口：`get_companies()`、`get_stock_prices(stock_codes, start_date, end_date)`、`get_financials(stock_codes, as_of_date)`、`get_news(stock_codes, start_date, end_date)`、`get_documents(stock_codes)`、`get_graph()`、`get_events(start_date, end_date)`、`save_predictions(records)`。日期筛选区间两端包含；财务查询仅返回截至 as_of_date 已披露记录。列表数据返回 list[dict]，C 自行转 DataFrame；文件和 MySQL 实现返回相同字段。V1 使用 FileRepository；V2 使用 MySQLRepository（支持参数化 SQL，事务和唯一键去重）。B 维护测试夹具，A/C/D 可在没有线上数据时并行开发。

## 6. 公共 HTTP API 契约

JSON 成功响应：`{"code":200,"message":"success","data":{...}}`；失败响应：`{"code":400,"message":"具体原因","data":null}`，HTTP 状态与 code 一致。参数错误400、资源不存在404、外部数据源失败502、内部错误500。禁止返回 NaN/Infinity；列表为空时返回空数组。文件下载直接返回文件及 Content-Type、Content-Disposition，不包 JSON。

| 方法与路径 | 输入 | data输出 | 负责人/版本 |
|---|---|---|---|
| GET /api/companies | stage（可选） | items: 企业列表 | B/V1 |
| GET /api/stocks | stock_code,start_date,end_date | items: OHLCV记录 | B/V1 |
| GET /api/news | stock_code,start_date,end_date | items: 新闻记录 | B/V1 |
| POST /api/documents/upload | multipart file,stock_code | doc_id,text,page_count | B/V1 |
| GET /api/graph | 无 | nodes,edges | A/V1 |
| POST /api/simulate | source_node,shock_pct,scenario,weights（可选） | nodes,edges,ranking,assumptions | A/V1 |
| POST /api/events/analyze | news_id 或 text | event, evidence, review_status | A/V2 |
| GET /api/indicators | stock_code,start_date,end_date | items: 指标时间序列 | C/V1 |
| GET /api/statistics | stock_codes（逗号分隔）,start_date,end_date | correlation,profiles,distributions,scatter | C/V1 |
| POST /api/crawl | source_type,stock_code,keyword,max_pages | fetched,inserted,duplicates,errors | B/V2 |
| GET /api/data/query | dataset,stock_code,start_date,end_date,limit,offset | items,total | B/V2 |
| POST /api/ml/train | model_type,train_end,test_start,test_end,feature_set | run_id,metrics,model_version | C/V2 |
| POST /api/ml/predict | model_type,stock_code,as_of_date | prediction,model_version,as_of_date | C/V2 |
| GET /api/ml/evaluation | run_id | metrics,series,confusion_matrix,clusters（按模型返回） | C/V2 |
| GET /api/export | dataset,format,查询参数 | 文件下载 | D/V1/V2 |

统一模型类型 classification/regression/clustering；feature_set 为 baseline 或 enhanced（增强特征可用时）。爬虫 source_type 为 news/document；站点通过服务端白名单映射，不接受任意 URL；限制页数、超时与请求频率。`shock_pct` 使用百分数单位（20 表示 20%），与收益率小数单位明确区分。模拟 API 示例：

```json
{"source_node":"stage:lithium","shock_pct":20,"scenario":"cost_increase","weights":{}}
```

```json
{"code":200,"message":"success","data":{
  "nodes":[{"node_id":"stage:lithium","exposure":20},{"node_id":"stage:battery_material","exposure":12}],
  "edges":[{"edge_id":"e1","from":"stage:lithium","to":"stage:battery_material","contribution":12}],
  "ranking":[{"node_id":"stage:battery_material","exposure":12}],
  "assumptions":{"weight_type":"assumed","unit":"scenario_index"}
}}
```

图谱返回 nodes/edges 沿用第5节字段；D负责映射为 ECharts 的 id/name/source/target。指标 items 至少包含 trade_date、daily_return、return_5d、volatility_20d、ma5、ma20、volume_change。statistics 的 correlation 使用 `{labels,matrix}`；profiles 为 `{stock_code,metrics}` 数组；distributions 为 `{stock_code,values}` 数组；scatter 为 `{stock_code,return,volatility}` 数组。模型预测分类输出 label, probability（未校准概率需明确），回归输出 volatility，聚类输出 cluster_id。尚未定义的扩展字段由接口负责人写入 `docs/contracts/` 的 JSON 样例，经相关成员确认后再修改。禁止 AI 自行更改公共字段或路由。

## 7. 成员 A：基础架构、图谱及风险传导（暂定）

### V1 开发任务

- [ ] A01 建立项目骨架、应用工厂、配置、Blueprint注册及公共错误响应；提交可启动的空壳。
- [ ] A02 与 B 确认研究企业、行业环节及关系资料，整理图谱节点和关系文件，记录出处。
- [ ] A03 实现 `graph_builder.py`，读取图谱数据生成 NetworkX DiGraph，校验节点、边、权重及环路。
- [ ] A04 实现 `risk_engine.py`：支持原材料成本上升、供应收缩、下游需求下降三种独立情景（方向按情景配置），计算节点敞口、路径和排名。
- [ ] A05 实现 GET /api/graph、POST /api/simulate，返回图谱及模拟结果；提供 D 可直接使用的 JSON 样例。
- [ ] A06 编写单元测试和敏感性分析（比较低/中/高假设权重），记录报告素材。

### 风险算法规则（第一版）

使用无环有向传播子图，拓扑排序后逐层处理。源节点敞口 S = shock_pct（有符号的情景指数）；其他节点 `R[v] = Σ(R[u] × weight[u,v] × direction[u,v])`。对同一情景的入边权重和限制 ≤1，拒绝不满足条件的配置；源节点固定为输入值。只计算从源可达的传播边，其余为0。企业节点按已确认的产业环节映射得到行业情景敞口，并明确不是企业独立实测风险。需求下降可用独立反向传播子图，不能与成本正向边混为有环图。用户参数变更不得修改默认关系表。

测试示例：20 × 0.6 = 12；12 × 0.4 = 4.8；零冲击全零；负向边符号反转；多父节点按上述公式求和；环路、非法权重和不存在的节点返回错误。默认权重必须明确标注为假设参数，非真实经济传导弹性。

### V2 开发任务

- [ ] A07 实现 `event_analyzer.py`：输入新闻/公告文本，调用 LLM API 或基于规则的离线方案，输出第5节事件结构；LLM结果进行字段、枚举、节点及原文证据校验。
- [ ] A08 保存抽取结果与证据、模型版本和核验状态；不可信结果标为待审核，不用于历史特征。无 Key 时可读已核验缓存或使用规则，不能伪装为在线推理。
- [ ] A09 与 C 协作提供可用的历史事件/传播特征，必须有当时可用的日期与真实事件幅度；无法获得时不强行生成，改做独立情景分析。
- [ ] A10 完成 V2 系统集成、运行说明、版本标签、全链路测试及交付检查。

**验收**：图谱能加载；同一输入得到确定性结果；修改冲击或权重后输出正确；所有边有来源或假设标识；事件结果可追溯；程序无 Key 仍可运行主要分析。报告输出：架构图、风险公式、图谱截图、案例计算、敏感性分析、测试结果及局限性。

## 8. 成员 B：数据采集、清洗与 MySQL（暂定）

### V1 开发任务

- [ ] B01 首先测试候选数据源。行情可用 AKShare；新闻可考虑新浪财经；公告可考虑上市公司官网、巨潮资讯。检查访问许可、字段、日期范围、实际返回数据；记录失败与备选来源，不绕过访问限制。
- [ ] B02 获取真实历史 OHLCV、公司清单、财务数据，形成标准 CSV；采集一批可追溯新闻及公告样本。
- [ ] B03 实现 CSV/JSON/PDF 读取与清洗，PDF使用 pdfplumber 提取文本，保留页码或文档定位；扫描件无文本则明确提示。
- [ ] B04 实现 FileRepository、企业/行情/新闻查询和文档上传接口；限制文件大小、扩展名及保存路径。
- [ ] B05 提供 A/C/D 可直接使用的小样本数据、数据字典、来源清单及清洗前后统计。

### V2 开发任务

- [ ] B06 编写实际网页新闻爬虫：Requests 获取允许访问的网页，BeautifulSoup/正则提取标题、正文、时间、链接；支持关键词/公司及页数参数。
- [ ] B07 编写实际公告文献爬虫：解析公开公告列表及 PDF 链接，下载并解析可访问文件。行情 API 是补充，不能替代这两类爬虫。
- [ ] B08 实现统一清洗：时间转换、文本去噪、单位转换、去重、缺失标记、字段校验；保留真实极端波动，不用未来数据填补历史缺失。
- [ ] B09 实现 schema.sql、MySQLRepository、参数化查询、唯一键、事务及失败回滚；支持初始化与真实快照导入。
- [ ] B10 实现 /api/crawl、/api/data/query；记录采集数量、去重数量、入库数量和错误，重复执行不产生重复记录。
- [ ] B11 和 C 验证模型从 MySQL 读取的数据与文件模式一致，提供查询示例和测试结果。

**验收**：两类爬虫确有联网采集记录；至少一个日期/公司条件查询成功；数据库可在新环境初始化；原始与清洗后记录数量可解释；抓取失败明确报错；真实数据及来源可复现。报告输出：数据源、爬虫原理、清洗规则、数据库表结构、SQL查询、采集日志及截图。

## 9. 成员 C：指标分析、机器学习（暂定）

### V1 开发任务

- [ ] C01 从 FileRepository 读取行情和财务数据，按股票、日期排序。
- [ ] C02 实现日收益率 close[t]/close[t-1]-1、过去5日累计收益率、MA5、MA20、过去20日收益率标准差（日波动率）、成交量变化率、负债率、利润增长率；明确缺失和零分母处理。
- [ ] C03 实现相关系数、收益率分布、企业收益/波动散点数据、标准化财务画像等统计计算；样本不足不输出虚假结果。
- [ ] C04 提供 /api/indicators、/api/statistics，返回 D 所需图表数据及指标单位说明。

### V2 开发任务

- [ ] C05 从 MySQLRepository 获取历史记录，构建公司—交易日样本。预测时点定义为交易日 t 收盘后，输入只使用此时已公开的信息。
- [ ] C06 分类：RandomForestClassifier；标签 `close[t+5]/close[t]-1 <= -0.05`（未来5日累计收益率显著下跌），输出分类及概率。报告中说明阈值为实验定义。
- [ ] C07 回归：Ridge；目标为 t+1 至 t+5 五个日收益率的样本标准差，输出日波动率小数。
- [ ] C08 聚类：StandardScaler + KMeans（初始 k=3，结合样本和轮廓系数选择），以公司—月特征快照为样本；输出簇编号、中心、轮廓系数，按实际结果解释画像。对新样本调用 predict 分配簇，非未来收益预测。
- [ ] C09 时间划分：建议训练2023–2024、测试2025（以真实覆盖范围调整），所有股票按同一日期切分；删除训练末尾标签窗口跨入测试期的样本。Scaler、缺失值处理、参数选择仅在训练集拟合；调参用时间序列验证。
- [ ] C10 评估：分类输出混淆矩阵、Accuracy、Precision、Recall、F1、ROC-AUC（类别不足则标记不可用）；回归输出 MAE、RMSE、R²；聚类输出轮廓系数和簇规模。保存实际预测与真实值，不能生成虚假准确率。
- [ ] C11 对照实验：分类对比多数类基线，回归对比历史波动率基线；如果历史事件/产业链特征有可靠覆盖，再增加 baseline（行情）与 enhanced（行情+事件/产业链特征）对照，使用完全相同的测试样本。无法获得时只做基线比较并报告原因。
- [ ] C12 保存 joblib 模型及特征顺序、训练区间、参数、评估数据和版本；实现训练、预测、评估接口；记录训练耗时和实际样本量。

建议 CPU 小规模模型，随机种子42，随机森林100棵树、max_depth=8作为初始参数；无需 GPU。不得加载来自不可信来源的 joblib 文件。新闻无记录与已确认无事件必须区分；财务数据按披露时间关联；历史关系无有效日期不得回填；禁止把手动模拟的冲击值直接作为历史训练特征。

**验收**：三种模型真实执行，至少分类/回归有独立测试集和基线，聚类能对新样本分组；结果可复现；训练和预测能够通过前端触发或读取实际模型结果；预测日期超出数据范围时明确提示。报告输出：特征表、指标公式、标签定义、模型参数、样本量、划分方式、指标与可视化、对照结果及局限性。

## 10. 成员 D：前端、可视化与文件导出（暂定）

### V1 开发任务

- [ ] D01 建立共用导航、页面布局、CSS、JS 请求工具、错误/加载/空数据状态；采用本地 ECharts，不要求复杂动画。
- [ ] D02 数据总览：公司搜索/行业下拉框/日期控件，调用企业、行情、统计接口，展示实际数据。
- [ ] D03 图谱页面：ECharts graph，展示节点类别、关系、证据链接；点击节点查看详情。
- [ ] D04 风险模拟页面：情景选择、冲击幅度滑块、传导权重设置、运行按钮；展示结果排名及路径，同时标明假设指数含义。
- [ ] D05 文献上传：PDF上传控件、解析结果及错误提示；与 B 联调。
- [ ] D06 实现下列10类独立图表，所有图表必须由真实分析结果或明确标识的情景模拟结果驱动，禁止把开发 mock 当正式结果。
- [ ] D07 实现 CSV、Excel、JSON 下载（web/exporter.py 调用公共数据服务及分析函数），图表 PNG 使用 ECharts 导出；验证文件实际可打开。

| 图表类型 | 用途 | 数据提供者 |
|---|---|---|
| K线图 | 股票 OHLC | B |
| 折线图 | 收益率或移动平均趋势 | C |
| 柱状图 | 风险敞口排名 | A |
| 环形图 | 已采集企业所属产业环节占比 | B |
| 热力图 | 企业收益率相关矩阵 | C |
| 雷达图 | 标准化财务/市场指标画像 | C |
| 散点图 | 收益率与波动率关系 | C |
| 箱线图 | 企业收益率分布 | C |
| 关系图 | 产业链节点与依赖关系 | A |
| 桑基图 | 非负的传播贡献绝对值，符号另行注明 | A |

### V2 开发任务

- [ ] D08 数据采集中心：新闻/公告来源选择、关键词、公司及页数输入、采集按钮、日志及入库统计；数据库查询表格及分页。
- [ ] D09 事件分析界面：选择新闻、调用事件抽取，展示结构化结果、原文证据和核验状态。
- [ ] D10 模型分析页：模型类型、日期、特征组选择，调用训练/预测/评估接口；分类展示混淆矩阵、回归展示真实/预测曲线、聚类展示分组与中心。
- [ ] D11 与 A/B/C 完成接口联调、全部控件验证、截图与导出测试；离线模式下明确标明不可用的联网和 MySQL 功能。

**验收**：至少8类独立图形，目标10类；控件改变参数确实影响结果；接口失败有提示；四种导出格式可打开；V2 能由页面实际触发爬虫、查询及模型功能。报告输出：页面结构、控件交互、接口调用过程、图表与导出截图。

## 11. 并行开发与集成顺序

| 阶段 | A | B | C | D |
|---|---|---|---|---|
| M0 契约冻结 | 建骨架、图谱样例 | 验证数据源、数据样例 | 确认特征/标签与输出 | 确认接口、建页面框架 |
| M1 V1 | 图谱、模拟 | 文件读取、清洗 | 指标与统计 | 10类图表、导出 |
| M2 V1联调 | 注册接口、测试 | 真实快照 | 数据核验 | 截图、交互测试 |
| M3 V2 | 事件抽取与集成 | 爬虫、MySQL | 三类ML、评估 | 采集与模型页面 |
| M4 V2联调 | 全链路测试 | 入库、查询验证 | 复现实验 | 页面、导出、截图 |
| M5 交付 | 汇总、打包 | 自己的报告 | 自己的报告 | 自己的报告 |

M0 必须先完成，否则各 AI 可能自行发明不兼容的数据格式。B 先交一小份真实数据或明确标注的测试夹具，不必等完整爬虫；A/C 提供接口 JSON 样例；D 使用样例先开发，联调后移除 mock。不要安排四个人顺序等待。

建议分支 `feature/risk-engine`、`feature/data-service`、`feature/analysis`、`feature/frontend`，通过 PR 合并到 `dev`，稳定后合并 `main`。公共契约、依赖、目录结构变更需先同步四人。每人提交自己的代码、测试和报告素材；不要让组长代写所有模块。

## 12. AI 辅助开发约束（每位成员均应提供给 AI）

1. 先阅读本文件和仓库已有代码、`docs/contracts/`，确认自己的角色和当前里程碑，再列实现计划。
2. 只修改本角色负责目录；不得未经沟通重写公共架构、数据字段、路由或其他成员代码。需要变更时先提出具体契约修改建议。
3. 优先实现必做任务，不能为了技术炫技引入未约定的框架。不要生成只有界面而无真实逻辑的占位实现作为交付。
4. 模块顶部中文注释包含模块名、负责人姓名/学号（暂用 TODO，成员自行填写）、用途；每个函数写中文 docstring 说明功能、参数、返回值；关键代码行添加中文注释说明原因。
5. 禁止编造金融数据、企业供应关系、模型性能、数据源成功率。测试数据必须明确标记，正式分析使用真实记录或明确标注的假设情景。
6. 编写异常处理及测试，实际运行测试；不能把未执行测试说成通过。API Key、数据库密码只放本地 .env，禁止提交；外部数据源必须遵守访问规则。
7. 完成任务时列出改动文件、运行指令、测试结果、接口样例、未完成项，并将报告素材保存到 `docs/report/<角色>/`。

可直接发送给 AI 的启动指令：

> 请完整阅读 `docs/DEV_SPEC.md`。我负责成员【A/B/C/D】模块，当前开发阶段为【M0/M1/M2/M3/M4】。先检查仓库已有代码和公共契约，按照对应任务编号逐项实施。严格遵守目录、字段、接口及注释约定，不修改其他成员负责模块。若依赖模块尚未完成，请基于公共契约使用明确标记的测试夹具，并说明联调方式。完成后运行测试，输出修改清单、运行方式、真实测试结果、报告素材及遗留问题。不得虚构数据或实验指标。

## 13. 提交前验收清单

- [ ] V1 在新环境按照 README 安装依赖后可启动，使用真实数据完成文件读取、分析、图谱、情景模拟、8类以上图表和多格式导出。
- [ ] V2 在配置 MySQL 后可通过前端进行两类实际爬取、清洗入库、条件查询和三类机器学习；另有离线分析模式。
- [ ] 两版本分别保留完整代码、运行说明、真实样本及来源、依赖版本；不提交真实密码和 API Key。
- [ ] 所有图表、模型评价及运行截图均来自真实执行，模拟情景标注清晰；无 GPU 依赖。
- [ ] 每份实验报告有独立问题描述、设计思路、四人工作量、代码、运行截图（V1≥8，V2≥10）、实验收获及全员签名。
- [ ] 模块个人信息、函数注释、关键行注释完整；压缩包命名满足教师要求。

## 14. 尚待小组确认的事项

本文档是开发规范而非已完成的代码或已验证的实验结果。新能源汽车产业链、研究日期、企业数量、算法初始参数、接口及风险公式为建议基线。数据源实际访问、历史新闻覆盖、关系证据、真实事件幅度、模型效果均尚未验证。首个里程碑必须由 B 测试数据源并由 A/C 共同确认可用范围；无法获得可靠历史事件时，保留真实行情机器学习与独立情景模拟，不虚构数据或因果结论。A/B/C/D 均为暂定角色；具体成员与工作量由小组自行决定。
