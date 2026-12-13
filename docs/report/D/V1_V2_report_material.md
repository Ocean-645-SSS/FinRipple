# 成员 D V1/V2 报告素材

负责人：TODO（姓名/学号）

姓名和学号未在仓库材料中提供，按 `AGENT.md` 及开发规范保留 TODO；需成员 D 本人填写。

## 负责范围与实现内容

- 按开发规范第 10 节，成员 D 负责 `web/` 页面、静态资源和模板、D 模块测试及 `docs/report/D/` 报告材料。此前轮次按用户明确要求同步了 README 当前状态和规范中的 D 任务复选框；没有调整公共数据字段或 B/C 的业务代码。
- 工作台通过现有接口展示企业筛选、行业筛选、行情、指标、统计、图谱、风险模拟、PDF 上传、事件分析、数据采集/分页查询及模型训练/预测/评估。
- 十类图表的数据映射：K 线使用 OHLC；趋势使用指标接口；风险排名使用用户提交模拟的排名；产业环节环图按企业接口返回的 `stage_id` 计数；热力图使用统计接口 `correlation.labels/matrix`；雷达图使用画像 `metrics` 中的横截面 z 值；散点图使用返回的收益/波动；箱线图从返回的收益率分布计算五数概括；关系图使用图谱节点、边、来源与证据字段；桑基图使用模拟边的非负 `abs_contribution`，并在提示中显示贡献正负号。
- 图谱、桑基图和散点图 tooltip 的文本/链接统一经 `esc()` 做 HTML 转义；总览排名/桑基图在未运行模拟时显示“先在风险传导页运行模拟”的前置提示，不伪造模拟结果。
- 无记录的图表显示空数据提示，不生成示例金融记录。风险模拟图明确标注为基于假设权重的情景指数。
- 风险模拟结果增加传播路径表，展示目标、节点路径、有效系数、路径贡献和边 ID；实际文件模式 API 冒烟返回 5 条路径供页面渲染。
- 页面初始化读取 `/api/health`：文件模式提示本地快照/离线分析可用、MySQL 未启用，并说明采集仍取决于网络/外部站点；MySQL 模式显示数据库模式提示。
- 多公司分析中，统计图按选中公司集合查询；K 线和趋势使用单独选择的代表企业，页面同时显示代表企业名称与代码，避免将一家公司行情误认为汇总行情。
- 行情分页请求遵守接口 `limit <= 1000`；趋势图将日收益率百分比和前复权价格分置左右坐标轴，避免收益序列被价格尺度压扁。
- 总览支持企业名称/代码搜索；查询开始时先清空旧图，错误或筛选无记录时保持空态；API 请求显示统一处理中状态，窗口变化时重设 ECharts 尺寸。
- 数据导出区可选择企业、行情、财务、新闻或文献数据集，再下载 CSV/Excel/JSON；每张图卡右上角均可单独导出 PNG，工具栏“当前图 PNG”优先导出最后点击的图表，避免误导出第一张图。
- D07 支持按总览多选企业导出：页面把 `companies.selectedOptions` 的全部代码以逗号分隔的 `stock_codes` 传给后端，后端新增 `_valid_stock_codes`（六位简写归一化、空项忽略、去重保序），`stock_codes` 与旧 `stock_code` 并存并取并集；数据导出区显示“已选 N 家企业，导出仅含所选企业”/“已选 0 家，导出全部企业”的随选提示。
- D08 采集响应用 `statgrid` 展示 `fetched`/`inserted`/`duplicates`/`errors` 计数与错误列表，原始 JSON 放入 `details` 折叠，便于核对实际入库结果。
- D09 事件响应拆为“事件 / 证据 / 核验状态”三块：展示事件类型、来源节点、方向、证据链接（仅允许 HTTP/HTTPS）、核验徽标与 `validation_notes`，原始 JSON 放入 `details` 折叠。
- 图谱节点点击详情中的来源地址显示为仅允许 HTTP/HTTPS 的可点击链接，并以新标签页打开。
- 分类混淆矩阵坐标轴从服务端矩阵维数生成；聚类图按 `series.cluster_id` 显示分组样本数，并新增 2 簇 × 8 维中心表（读取 `metrics.centers`，不自行编造维度），中心值来自服务端真实结果。
- 新增契约路径 `GET /api/export?dataset=stocks&format=csv`，经当前 Repository 读取 companies、stocks、financials、news、documents，支持 `csv`、`xlsx`、`json` 及股票代码、日期、关键词筛选。`stock_code` 接受六位数字或带交易所后缀并归一化，日期严格为 `YYYY-MM-DD`（不再接受 `20250101` 这类紧凑格式），非法参数返回 400；合法空结果返回 200 并以 `X-Result-Count: 0` 区分。附件使用真实下载响应及对应 MIME 类型。
- PDF 上传、采集、模型及事件分析仍依赖上游 API、本地数据或外部服务，页面呈现实际响应/错误，不用前端夹具冒充运行结果。
- 注释规范（2026-12-11 复核）：`web/templates/index.html` 内联脚本顶部有项目名、模块名、负责人 TODO、用途和对应实验；45 个顶层 JS 函数全部有“功能/参数与返回”中文说明；请求分发、图表空态、总览局部降级、模拟权重、分页边界、评估分流、导出范围、采集统计、聚类中心等关键分支补 `/* 关键逻辑：… */` 行内注释。`web/exporter.py`、`web/routes.py` 的模块/函数 docstring 与关键行注释此前已符合规范。新增 `test_frontend_js_functions_have_chinese_documentation` 作为回归守卫。
- 界面改版（用户参考图要求）：保留全部页面 ID、JS 函数、接口和导出能力，按浅蓝灰底、白卡片、森林绿主操作、琥珀提醒重做 5 个页面的信息层级；标题、按钮和配色收敛，增加留白与右侧运行状态/导出栏，图表改为 12 列响应式布局；K 线保留国内红涨绿跌并注明与品牌色无关，风险页继续标注“情景分析·非实际损失”。改版截图见 `redesign-overview-1440.png`、`redesign-overview-full-1440.png`、`redesign-overview-1280.png`、`redesign-overview-1100.png`、`redesign-overview-390.png`、`redesign-risk-1440.png`、`redesign-risk-simulated-1440.png`、`redesign-documents-1440.png`、`redesign-collection-1440.png`、`redesign-collection-query-1440.png`、`redesign-models-1440.png`；本轮 `tests/test_web.py` 41 passed（含 4 条可执行行为测试与 1 条 JS 注释规范守卫）。

## 运行方式和接口样例

```powershell
python app.py
```

浏览器访问 `http://127.0.0.1:5000/`。静态 ECharts 使用仓库内 `web/static/vendor/echarts.min.js`。

单企业导出：

```http
GET /api/export?dataset=stocks&format=xlsx&stock_code=300750.SZ&start_date=2025-01-01&end_date=2025-12-31
```

多选企业导出（D07，QA 实际使用）：

```http
GET /api/export?dataset=stocks&format=csv&stock_codes=002460.SZ,002466.SZ,688005.SH
```

成功时响应为附件，文件名形如 `finripple-stocks.xlsx`。可用 `format=csv` 或 `format=json`。`stock_codes` 与 `stock_code` 可同时使用，后端取并集；空项被忽略，六位代码按契约归一化，重复代码去重。缺少参数、数据集或格式不支持、日期不合法（包括 `20250101` 这类紧凑格式）、股票代码不合法、起止日期反向时返回 HTTP 400 和契约错误结构：

```json
{"code":400,"message":"format 必须为 csv、xlsx 或 json","data":null}
```

行情导出默认遵循 Repository 的普通行情读取行为；收益率分析由分析 API 标注的 `adjust_type` 决定。没有为导出私自新增复权查询字段。

## 测试记录（2026-12-10～11）

- `python -m pytest tests/test_web.py -q`：**41 passed**（补 JS 注释后复跑 9.04s；t6 阻断项修复后为 40 passed/9.27s；t3 修复轮为 36 passed/8.40s；`qa_notes.md` 记录的验收基线为 27 passed/8.22s，随后 `c63f33b` 新增 1 条隐藏页 resize 守卫用例）。新增 `test_frontend_js_functions_have_chinese_documentation`：遍历模板内 45 个顶层函数，缺 `// 功能：` 即失败，并检查模块注释与 `/* 关键逻辑：` 行内注释；其余 40 条覆盖多代码企业过滤、六位简写+空项+去重、`stock_code` 与 `stock_codes` 并集、非法多代码 400、多选导出提示、D08/D09 结构化入口、空 CSV 表头、分页边界、页数控件、聚类中心、导出范围文案、离线提示、`allSettled` 局部渲染、Node 执行 `pageOffsetFor()`、stub DOM 页数校验、空 CSV 字节/表头、`/api/data/query` offset 边界、`resizeVisibleCharts()` 与 `offsetParent !== null` 守卫等。
- `python -m pytest -q`：**88 passed, 4 warnings**（补 JS 注释后复跑 24.57s；`tests/test_web.py` 41 passed）。上一轮记录的 26 个 `tmp_path`/`PermissionError` setup 错误在本轮 `danger-full-access` 环境下未复现；`c63f33b` 修复后全量套件无失败（队长复跑 21.68s，本轮复跑 25.42s）。
- D07 多选导出冒烟：`/api/export?dataset=stocks&format=csv&stock_codes=002460.SZ,002466.SZ,688005.SH` 返回 HTTP 200；`docs/report/D/qa-export-3companies.csv` 共 **2,181 行数据 + 1 行表头**，`stock_code` 仅 3 个值且各 727 行（002460.SZ/002466.SZ/688005.SH），与页面“已选 3 家企业”提示一致。非法多代码返回 400。
- 单企业导出冒烟（上一轮）：`GET /api/export?dataset=companies&format=csv&stock_code=300750.SZ` 返回 **HTTP 200**、`text/csv; charset=utf-8`、`finripple-companies.csv`、`X-Result-Count: 1`；`stock_code=badcode` 与 `start_date=20250101` 均返回 400。
- D05 真实 PDF 冒烟（本轮 QA 在 `danger-full-access` 下复验）：对 `data/sample/pdf/e669d99607ed38fc6b48a7c99f381ddcc1f490c2991d0ce35c35ea1a469b84c0.pdf` 上传返回 **HTTP 200**，`pages=2`、`text_chars=1293`，正文首行含“证券代码：300750 证券简称：宁德时代 公告编号：2026-104”，页面渲染成功（历史 QA 记录；截图已移除）。此前受限沙箱的 `TemporaryDirectory` `PermissionError`/HTTP 500 本轮未复现。
- D08 采集冒烟：新闻源首次 `{"fetched":2,"inserted":2,"duplicates":0,"errors":[]}`，重复采集 `{"fetched":0,"inserted":0,"duplicates":2,"errors":[]}`；公告源首次 `fetched=5, inserted=5, duplicates=5, errors=[]`。MySQL 模式另起 `5101`，`/api/health` 返回 `data_mode=mysql`，查询 `stocks` 总数 7,270。2026-12-11 23:40 复核：本机 MySQL 8.0.44（3306/PID 7432）可用，`stocks` 页面显示“记录 1–100 / 总数 7270（第 1/73 页）”；但当前库无 `adjust_type=qfq` 行情，`/api/indicators`、`/api/statistics` 返回 502，总览指标图显示错误空态，需 B 导入 qfq 后复验。对应旧 UI 截图已移除，当前采集页面证据见 `redesign-collection-query-1440.png`。
- D09 事件冒烟：规则模式返回 `analysis_mode=rule_based`、`model_version=rule_v1.0`、`event_type=cost_decrease`、`source_node=stage:battery`、`direction=-1`、核验“已核验”，并给出 `validation_notes`（历史 QA 记录；截图已移除）；LLM 模式返回 `analysis_mode=llm_api`、`model_version=deepseek-chat`、同类事件字段与证据原文“宁德时代主动降低电芯价格，让出一部分利润”（历史 QA 记录；截图已移除）。`/api/health` 在 `5100`/`5101` 均返回 `llm_configured: true`。
- D10 模型流程：分类/回归/聚类训练与评估、分类预测均返回 200。分类 accuracy 0.643277、f1 0.153539、roc_auc 0.518185（baseline accuracy 0.905462）；回归 mae 0.009919、rmse 0.013679、r2 0.150396；聚类 silhouette 0.393903、k=2，簇规模 88/32，聚类中心 2×8 已在页面渲染为可读表格；预测 `002460.SZ` @ `2025-12-31` 返回 label 0、probability 0.464084、`model_version=classification-1.0.0`。旧 UI 的功能截图已移除，当前模型页界面见 `redesign-models-1440.png`（训练前空态）。
- D11 浏览器全流程：总览 3 家企业（行情/指标各 727 条、10 张图）→ 图谱与情景（排名 3、路径 5、桑基图）→ 回总览补全排名/桑基图并导出 2,181 行 CSV → 文献上传/事件规则+LLM → 采集与查询 → 模型训练/评估/预测 → MySQL 模式查询，全部走通。历史轮生成的 `qa-00`～`qa-29` 与 `after-fix-*` 旧系统截图已于 2026-12-13 从仓库移除；保留 `qa-browser-log*.json`、`qa-export-3companies.csv` 作为执行记录。当前系统界面证据为 11 张 `redesign-*` 截图，覆盖五个页签、1440/1280/1100/390 宽度及模拟前后状态，满足 V1≥8、V2≥10 的数量要求。
- `node --check` 对从 `web/templates/index.html` 提取的内联脚本：**通过**。`py_compile`：**通过**。临时文件不写入仓库。
- 浏览器控制台异常（原为非阻断问题，现已修复并复验）：`c63f33b` 在 `web/templates/index.html` 新增 `resizeVisibleCharts()`，只对 `offsetParent !== null` 的图表执行 `resize()`，window resize 与页签切换均接入该守卫；`tests/test_web.py` 增加对应静态回归。历史轮 `qa-browser-log.json` 记录 10 条 `TypeError: Cannot read properties of null (reading '0')` pageerror；修复轮以 `t6-run.js` 重跑 2×7 种 viewport×5 页签共 70 次切页/resize，`qa-browser-log-after-fix.json` 记录 `pageErrors=0`、`consoleErrors=0`、`failedRequests=0`，10/10 checks 通过（含分页、新闻页数输入 3 保留并报错、空 CSV、聚类中心、390×844 五页签实测无页面横向溢出——结果表/聚类表在卡片内横向滚动）。原文与口径见 `docs/report/D/qa_notes.md` 8.1、第 11 节。
- favicon 404（已消除）：历史轮服务端日志 `GET /favicon.ico HTTP/1.1 404`；修复轮在 `<head>` 增加 `<link rel="icon" href="data:,">`，复验 `consoleErrors=0`。
- Git 核对：当前位于 `feature/frontend` 分支；D 代码/契约/报告提交依次为 `d1b3304 feat(web): per-chart PNG export and strict export validation`、`343c1d2 fix(web): escape chart tooltips and sync D report`、`6216aa8 feat(web): support multi-company export and structured D08/D09 results`、`5a6a110 docs(contracts): document multi-company export query`、`c63f33b fix(web): resize only visible charts`、`8034c12 docs(report): sync D report with D05-D11 QA results`、`2cbd4d3 feat(web): redesign dashboard with light SaaS layout`、`d86c3cb style(web): refine filter hint and document flow`、`327c5dc style(web): complete page-level workflow and collection query`、`43d9652 fix(web): 修复 D08 分页/页数并刷新 D11 验收证据`（D 功能最终提交）、`b6a60dd docs(report): verify local MySQL mode and add evidence`（MySQL 复核提交）、`7e57605 docs(web): document every frontend JS function in Chinese`（前端注释规范提交）、`a150716 chore: add complete project workspace for submission`（全项目工作区）。D 代码/测试/文档改动已全部提交。`6216aa8` 是 D10/D11 浏览器验收的代码基线；`5a6a110` 只更新导出契约示例；`c63f33b` 为 ECharts 隐藏页 resize 修复；`8034c12` 为报告同步。当前 `docs/report/D/` 仅保留 `redesign-*` 当前界面截图、日志与 CSV；旧 `qa-*`/`after-fix-*` 截图已按旧系统清理要求移除。
- 页面数据导出与截图：当前系统截图统一为 `redesign-overview-1440.png`、`redesign-overview-full-1440.png`、`redesign-overview-1280.png`、`redesign-overview-1100.png`、`redesign-overview-390.png`、`redesign-risk-1440.png`、`redesign-risk-simulated-1440.png`、`redesign-documents-1440.png`、`redesign-collection-1440.png`、`redesign-collection-query-1440.png`、`redesign-models-1440.png`，共 11 张，均为真实浏览器截图。旧系统截图、`finripple-kline.png`、`finripple-pie.png`、`overview-multi-company.png`、`risk-paths.png` 已从仓库移除；`finripple-companies.csv`、`qa-export-3companies.csv` 作为导出数据样本保留。

## 未完成项与联调事项

- D05、D08、D09、D10、D11 已按 `qa_notes.md` 的真实浏览器/API 结果验证通过，且 `FinRipple_DEV_SPEC.md` 中 D05–D11 已全部勾选（D01–D04、D06、D07 原已勾选），规范与报告一致。
- ECharts 页签切换空引用异常已由 `c63f33b` + 修复轮 `resizeVisibleCharts`/网格 `min-width:0` 修复并复验：历史 10 条 pageerror，复验 70 次切页/resize 为 0；对应回归用例已纳入 `tests/test_web.py`（41 passed）。
- D10 指标仅证明流程可运行：分类 f1 0.153、ROC-AUC 0.518，baseline accuracy 0.905 高于模型 accuracy 0.643；回归 R² 0.150。报告正文引用这些数字时应注明“仅流程演示，不代表预测能力”。
- 聚类中心向量各维对应的特征顺序依赖模型元数据/契约，页面不会自行命名或编造维度；统计 API 未提供的额外指标仍以空态展示。
- 环境项：本机 MySQL 8.0.44（3306/PID 7432）与 LLM key 已实测通过；换机器后的 MySQL、外部站点、LLM key 仍需复验。当前 MySQL 库缺 `adjust_type=qfq` 行情，`/api/indicators`、`/api/statistics` 返回 502，查询 `stocks` 正常（7,270 条）。

### 仍需用户/队长处理的事项

1. **5000 端口残留旧服务**：本机 `5000` 仍有 2026-12-10 启动的旧 `app.py`（QA 记录 PID 12312），其 `/api/health` 返回 `llm_configured: false`。打开 `http://127.0.0.1:5000` 会看到旧版本/旧配置；确认不需要后执行 `taskkill /PID 12312 /F`，日常验收统一用 `5100`（文件模式）或 `5101`（MySQL 模式）。检查命令：`netstat -ano | findstr :5000`。
2. **MySQL 依赖**：`DATA_MODE=mysql` 需要本机 3306 的 MySQL 服务保持运行（当前 MySQL 8.0.44，PID 7432；查询 `stocks` 7,270 条）。当前库缺 `adjust_type=qfq` 行情，指标/统计接口 502；默认文件模式不依赖 MySQL，MySQL 是可选数据源。
3. **LLM key**：当前 `.env` 中 DeepSeek key 有效（长度 35、`sk-` 前缀），D09 已真实调用成功；若 key 被轮换/删除，LLM 模式会失败。`.env` 已被 `.gitignore` 忽略，不要提交到仓库。
4. **D05 上传目录权限**：本机本轮上传/解析/入库成功；若在受限沙箱或其他机器出现 `PermissionError`，需保证 Flask 临时上传目录可写。
5. **Git 提交/打包**：D 报告、当前 `redesign-*` 截图、日志/CSV 已纳入版本库；旧系统截图已按 2026-12-13 要求移除。A/B/C 代码、`AGENT.md`、`.env.example`、`data/`、`models/` 等已由 `a150716` 统一提交；提交/打包前仍需确认不把 `.env` 等敏感文件加入版本库。
6. **成员姓名/学号**：仓库中未查到可信记录，报告与交付物保留 TODO，需成员 D 本人填写，不能代为编造。
