# FinRipple D10/D11 浏览器验收与环境阻塞清单

- 验收时间：2026-12-11 16:25–16:38（Asia/Shanghai）
- 代码版本：`feature/frontend` @ `6216aa8`（feat(web): support multi-company export and structured D08/D09 results）
- 文件模式服务：`http://127.0.0.1:5100`，`data_mode=file`
- MySQL 模式服务：`http://127.0.0.1:5101`，`data_mode=mysql`
- 浏览器：Google Chrome（Playwright 1.66，headless，viewport 1600×1000）
- 验收范围：只做浏览器/API 验收与记录；未修改任何业务代码，未修改 `docs/report/D/V1_V2_report_material.md`。新增内容仅为 `docs/report/D/qa-*` 截图、`qa-browser-log.json`、`qa-export-3companies.csv` 和本文件。

## 0. 结论摘要

| 项目 | 结论 | 主要证据 |
| --- | --- | --- |
| D10 训练/评估/预测 | 通过（三种模型均真实训练成功） | qa-24、qa-25、qa-26、qa-27；`/api/ml/*` 均 200 |
| D11 全流程 | 通过（总览→图谱→情景→采集→查询→文献/事件→模型） | qa-01～qa-29；页面文本与接口日志 |
| 离线/文件模式提示 | 通过 | qa-00；提示“当前为文件模式…” |
| MySQL 模式（D08） | 通过 | qa-28、qa-29；`/api/health` 返回 `data_mode=mysql` |
| D05 真实 PDF | 通过 | qa-21；上传真实 PDF 返回 2 页、1,293 字 |
| D08 联网采集 | 通过 | 新闻 2 条首次入库；公告 5 条入库；statgrid 展示 |
| D09 LLM key | 通过（本机 `.env` 已配置） | qa-23；`analysis_mode=llm_api`、`model_version=deepseek-chat` |
| 浏览器控制台 | 有 1 类非阻断异常 | ECharts tab 切换 resize 异常，见第 8 节 |

**功能流程没有失败项。** 唯一失败类记录是 ECharts 在切换页签时产生的非阻断 `pageerror`；另有 favicon 404 和一次自动化脚本选择器问题，均在下方给出原文与复现方式。

## 1. 页面/图表截图清单（共 30 张）

截图全部位于 `docs/report/D/`，命令和页面文本同时记录在 `qa-browser-log.json`。

- 模式与总览：`qa-00-offline-mode-notice.png`、`qa-01-overview-multi-company.png`、`qa-02-export-selection.png`、`qa-11-export-done.png`、`qa-16-overview-with-simulation.png`
- 总览图表：`qa-03-chart-kline.png`、`qa-04-chart-trend.png`、`qa-05-chart-pie.png`、`qa-06-chart-heatmap.png`、`qa-07-chart-radar.png`、`qa-08-chart-scatter.png`、`qa-09-chart-box.png`、`qa-10-chart-relation.png`、`qa-17-chart-rank.png`、`qa-18-chart-sankey.png`
- 图谱/传导/情景：`qa-12-risk-graph.png`、`qa-13-risk-simulation.png`、`qa-14-risk-paths.png`、`qa-15-risk-sankey.png`
- 采集与查询：`qa-19-collection-query.png`、`qa-20-collection-crawl.png`、`qa-28-mysql-mode.png`、`qa-29-mysql-query.png`
- 文献/事件：`qa-21-documents-pdf.png`、`qa-22-documents-event-rule.png`、`qa-23-documents-event-llm.png`
- 模型：`qa-24-model-classification.png`、`qa-25-model-regression.png`、`qa-26-model-clustering.png`、`qa-27-model-predict.png`

30 张中覆盖了 8 个以上页面/图表，满足 D10/D11 的截图数量要求。`qa-export-3companies.csv` 为页面“导出 CSV”实际下载文件；`qa-browser-log.json` 保存了各步 DOM 文本、控制台错误和失败请求。

## 2. 页面逐项检查

### 2.1 总览（V1 数据与图表）

- 打开 `http://127.0.0.1:5100/`，文件模式提示正常显示（qa-00）。
- 企业多选 002460.SZ、002466.SZ、688005.SH 后点击“查询并绘图”：
  - 页面文本：`筛选企业 3 家；行情/指标代表企业：赣锋锂业（002460.SZ）；行情 727 条；指标 727 条；收益口径 qfq`
  - K 线、收益率与移动平均、企业占比、相关矩阵、财务雷达、收益/波动散点、箱线图、产业链关系图均正常渲染。
  - 模拟前“模拟风险敞口排名”“传播贡献桑基图”显示“接口未返回可绘制记录”，并提示先在“图谱与情景”运行模拟；这是预期空态。
- 导出选择提示：`已选 3 家企业，导出仅含所选企业`；导出 CSV 实际 2,181 行，`stock_code` 仅 3 个值（002460.SZ 727、002466.SZ 727、688005.SH 727），说明 D07 多选导出真实生效。

### 2.2 图谱/传导/情景

- 产业链关系图正常渲染（节点含锂矿/锂盐、电池材料、动力电池、整车制造及企业节点）。
- 点击“运行模拟”后：
  - 提示：`本结果为基于假设传导系数的情景敞口指数，用于分析潜在传导路径与相对影响排序，不代表实际成本变动幅度、真实股票收益率或违约概率。；排名 3 项`
  - 排名：电池材料 12、动力电池 4.8、整车制造 2.16（截图为相对指数）。
  - 传播路径 5 条，例如 `锂矿/锂盐 → 电池材料` 有效系数 0.6、路径贡献 12；`锂矿/锂盐 → 电池材料 → 动力电池` 0.24/4.8；`锂矿/锂盐 → 动力电池` 0.2/4；整车路径 0.108/2.16、0.09/1.8。
  - 桑基图正常渲染（qa-15）。
- 回到总览重新“查询并绘图”后，排名和桑基图补全（qa-16、qa-17、qa-18），D11 情景→总览联动通过。

### 2.3 数据页（采集与查询）

- 公告文献采集（002460.SZ，1 页）：`采集完成：抓取 5 条，入库 5 条，去重 10 条，错误 0 条`；statgrid 显示 5/5/10/0，错误块显示“本次采集未报告错误”（qa-20）。
- 本地数据查询：`stocks`，无日期/企业过滤，`记录 1–100 / 总数 7270`（qa-19）。
- 查询表第一行列顺序由接口返回决定，截图可见 `adjust_type/amount/close/fetched_at/high/low/open/outstanding`；列较多，`stock_code` 在横向滚动区域。
- MySQL 模式同样查询 `stocks`，`记录 1–100 / 总数 7270`（qa-29）。

### 2.4 文献与事件

- PDF 上传真实 fixture：`data/sample/pdf/e669d99607ed38fc6b48a7c99f381ddcc1f490c2991d0ce35c35ea1a469b84c0.pdf`，页面显示 `解析完成：e669...，2 页`，正文含“证券代码：300750 证券简称：宁德时代 公告编号：2026-104 … 关于回购公司 A 股股份的进展公告”（qa-21）。
- 新闻查询后分别执行规则抽取和 LLM：
  - 规则：`analysis_mode=rule_based`、`model_version=rule_v1.0`、`event_type=cost_decrease`、`source_node=stage:battery`、`direction=-1`、核验徽标“已核验”，并显示 `validation_notes`：`原文未给出可直接核验的变动百分比，shock_magnitude 按契约置为 null。`（qa-22）
  - LLM：`analysis_mode=llm_api`、`model_version=deepseek-chat`、`event_type=cost_decrease`、`source_node=stage:battery`、`direction=-1`、核验徽标“已核验”，证据原文“宁德时代主动降低电芯价格，让出一部分利润”（qa-23）。
- 三块结构（事件/证据/核验状态）与原文安全链接均可见；原始 JSON 折叠在 `details` 中。

### 2.5 模型页（D10）

| 模型 | 结果 | 关键指标 |
| --- | --- | --- |
| 分类 | 训练/评估 200 | accuracy 0.643277，precision 0.098972，recall 0.342222，f1 0.153539，roc_auc 0.518185，n_samples 2380，confusion_matrix [[1454,701],[148,77]]；baseline accuracy 0.905462 |
| 回归 | 训练/评估 200 | mae 0.009919，rmse 0.013679，r2 0.150396，n_samples 2380；baseline mae 0.011198、r2 -0.069968 |
| 聚类 | 训练/评估 200 | silhouette 0.393903，k=2，cluster_sizes {0:88,1:32}（页面截图） |
| 预测 | 200 | 002460.SZ、as_of 2025-12-31：label 0，probability 0.464084，model_version classification-1.0.0 |

- 分类页显示混淆矩阵（qa-24），回归页显示真实/预测曲线（qa-25），聚类页显示簇样本数（qa-26）。
- 预测页 JSON 显示 `prediction.label/probability`、`as_of_date`、`run_id`（qa-27）。预测接口不会重绘评估图，截图是在分类评估结果上执行预测，避免图表与预测模型上下文不一致。
- 质量提示（非流程失败）：分类 f1 0.153、ROC-AUC 0.518，baseline accuracy 0.905 高于模型 accuracy 0.643；回归 R² 0.150。接口与展示正常，但模型效果有限，报告正文若引用指标应注明“仅流程演示，不代表预测能力”。

### 2.6 离线模式提示

- 文件模式首页提示原文：`当前为文件模式：本地快照和离线分析可用；MySQL 查询未启用。采集依赖网络和外部数据源，实际可用性以接口返回为准。`（qa-00）
- MySQL 模式首页提示原文：`当前为 MySQL 模式：数据库功能按本地配置启用；联网采集仍依赖外部站点和网络。`（qa-28）

## 3. D10 复现命令与结果

以下命令均在本机 `5100` 文件模式执行，实际返回 200；训练结果可在页面“读取评估”或 `qa-browser-log.json` 中复核。

```bash
# 分类训练
curl -sS -X POST http://127.0.0.1:5100/api/ml/train \
  -H 'Content-Type: application/json' \
  -d '{"model_type":"classification","train_end":"2024-12-31","test_start":"2025-01-01","test_end":"2025-12-31","feature_set":"baseline"}'

# 回归训练
curl -sS -X POST http://127.0.0.1:5100/api/ml/train \
  -H 'Content-Type: application/json' \
  -d '{"model_type":"regression","train_end":"2024-12-31","test_start":"2025-01-01","test_end":"2025-12-31","feature_set":"baseline"}'

# 聚类训练
curl -sS -X POST http://127.0.0.1:5100/api/ml/train \
  -H 'Content-Type: application/json' \
  -d '{"model_type":"clustering","train_end":"2024-12-31","test_start":"2025-01-01","test_end":"2025-12-31","feature_set":"baseline"}'

# 读取评估（把 <run_id> 换成训练返回的 run_id）
curl -sS 'http://127.0.0.1:5100/api/ml/evaluation?run_id=<run_id>'

# 预测
curl -sS -X POST http://127.0.0.1:5100/api/ml/predict \
  -H 'Content-Type: application/json' \
  -d '{"model_type":"classification","stock_code":"002460.SZ","as_of_date":"2025-12-31"}'
```

页面自动化还额外回归了 `tests/test_web.py`：`27 passed in 8.22s`。

## 4. D11 全流程复现顺序

1. 打开首页，选择 3 家企业 → 查询并绘图（行情/指标各 727 条，10 张图）。
2. 切换“图谱与情景” → 运行模拟（排名 3、路径 5、桑基图）。
3. 回到“V1 数据与图表” → 查询并绘图（排名/桑基图补全）→ 导出 CSV（2,181 行、仅 3 个代码）。
4. “文献与事件” → 上传真实 PDF（2 页）→ 查询新闻 → 规则抽取/LLM 分析（三块展示、核验徽标）。
5. “采集与查询” → 公告文献采集（statgrid 5/5/10/0）→ 本地查询（7,270 条）。
6. “模型分析” → 分类/回归/聚类训练与评估 → 预测（JSON 返回 label/probability）。
7. 首页提示文件模式；另起 `5101` MySQL 模式重复查询（7,270 条）验证数据源切换。

## 5. D05 真实 PDF 复现

```bash
curl -sS -X POST http://127.0.0.1:5100/api/documents/upload \
  -F "file=@data/sample/pdf/e669d99607ed38fc6b48a7c99f381ddcc1f490c2991d0ce35c35ea1a469b84c0.pdf" \
  -F "stock_code=002460.SZ"
```

实际结果：

```text
HTTP 200
doc_id = e669d99607ed38fc6b48a7c99f381ddcc1f490c2991d0ce35c35ea1a469b84c0
pages = 2
text_chars = 1293
text_head = 证券代码：300750  证券简称：宁德时代  公告编号：2026-104 ...
```

- 真实 PDF 正文被抽出并在页面渲染（qa-21）。
- 说明：此前轮次在受限沙箱中曾出现 Flask 上传临时目录 `PermissionError`；本轮在 `danger-full-access` 下未复现，上传、解析、入库均成功。若换机器仍出现该错误，需要用户保证 `TEMP`/上传临时目录可写。

## 6. D08 联网采集与 MySQL 复现

### 6.1 外部网络

```bash
curl -sS -o /dev/null -w '%{http_code}\n' https://www.chinanews.com.cn/
curl -sS -o /dev/null -w '%{http_code}\n' https://www.cninfo.com.cn/
```

本机实测两个站点均可访问（HTTP 200）。新闻采集与公告采集均实际走通：

```bash
# 新闻（空关键词、全部企业）
curl -sS -X POST http://127.0.0.1:5100/api/crawl \
  -H 'Content-Type: application/json' \
  -d '{"source_type":"news","keyword":"","stock_code":"","max_pages":1}'
# 首次：{"fetched":2,"inserted":2,"duplicates":0,"errors":[]}
# 重复：{"fetched":0,"inserted":0,"duplicates":2,"errors":[]}

# 公告（宁德时代）
curl -sS -X POST http://127.0.0.1:5100/api/crawl \
  -H 'Content-Type: application/json' \
  -d '{"source_type":"document","keyword":"","stock_code":"002460.SZ","max_pages":1}'
# 首次：fetched=5, inserted=5, duplicates=5, errors=[]
```

页面上“开始采集”默认带当前企业；对新闻源而言 `stock_code=002460.SZ` 可能无匹配新闻而显示 0 条（这是数据过滤结果，不是接口错误）。公告采集截图（qa-20）显示 5/5/10/0 的 statgrid，说明 D08 结构化展示生效。

### 6.2 MySQL 模式

本机 MySQL 3306 已运行；使用现有 `.env`/数据库配置另起：

```bash
FLASK_PORT=5101 DATA_MODE=mysql python app.py
curl -sS http://127.0.0.1:5101/api/health
# {"data_mode":"mysql", "llm_configured":true, ...}
curl -sS 'http://127.0.0.1:5101/api/data/query?dataset=stocks&limit=2'
# HTTP 200，返回股票记录；页面查询 7,270 条
```

数据库核对：`companies=10`、`news=60`、`documents=16`，`stock_prices` 可查询（页面 `总数 7270`）。MySQL 模式首页提示与文件模式不同（qa-28），查询页正常（qa-29）。默认文件模式不依赖 MySQL；MySQL 是可选数据源。

## 7. D09 LLM key 复现

- `.env` 已配置：`LLM_BASE_URL=https://api.deepseek.com`、`LLM_MODEL=deepseek-chat`、`LLM_API_KEY`（长度 35，前缀 `sk-`，非占位符）；`.env` 被 `.gitignore` 忽略，本文件不记录实际 key。
- `/api/health` 返回 `llm_configured: true`（5100 与 5101 均如此）。
- 复现命令：

```bash
curl -sS -X POST http://127.0.0.1:5100/api/events/analyze \
  -H 'Content-Type: application/json' \
  -d '{"news_id":"efd97259bc88f41a33d589fe9cc37f63be40883f5ddc3aa0665c2d22ccf285b4","mode":"llm"}'
```

实际返回关键字段：

```json
{
  "analysis_mode": "llm_api",
  "model_version": "deepseek-chat",
  "event_type": "cost_decrease",
  "source_node": "stage:battery",
  "direction": -1,
  "review_status": "verified",
  "evidence_text": "宁德时代主动降低电芯价格，让出一部分利润",
  "evidence_url": "https://www.chinanews.com.cn/cj/2023/02-22/9958434.shtml"
}
```

同一条新闻的规则模式返回 `analysis_mode=rule_based`、`model_version=rule_v1.0`，并带 `validation_notes`（qa-22）。因此 D09 的真实 LLM 调用已在本机验证，不是环境阻塞。

## 8. 失败项/异常原文与命令

### 8.1 ECharts 页签切换 pageerror（非阻断）

**现象**：总览图表加载完成后，切换任意页签，浏览器控制台出现：

```text
TypeError: Cannot read properties of null (reading '0')
    at Me (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:35:19252)
    at xP (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:45:490612)
    at http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:45:490470
    at gP (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:45:490500)
    at fP (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:45:489854)
```

**定位**：`web/templates/index.html:84` 的页签切换逻辑对 `Object.values(charts)` 全部实例执行 `resize()`（包括 `display:none` 页面内的图表），`:83` 的 window resize 同样如此。隐藏容器 resize 时 ECharts 内部取宽高得到 null，抛出上述异常。

**复现命令**：

```bash
node C:\Users\吴优\AppData\Local\Temp\qa-pw\repro-echarts.js
```

输出：

```text
errors after overview: 0
errors after tab switch: 1
Cannot read properties of null (reading '0')
```

完整 QA 流程（多次切页签）中 `qa-browser-log.json` 记录到 10 条同文案 `pageErrors`。

**影响**：异常发生在 ECharts 内部 resize 调用，图表仍正常渲染；本次 D10/D11 的所有功能流均通过。属于控制台噪声/潜在边界问题，不阻断验收。**修复建议**（本次未改代码）：只 resize 当前可见页签内的图表，或 resize 前判断 `instance.getDom().offsetParent` / 容器宽高为 0 时跳过。

### 8.2 favicon 404（无影响）

服务端日志原文：

```text
127.0.0.1 - - [11/Dec/2026 16:30:31] "GET /favicon.ico HTTP/1.1" 404 -
```

浏览器控制台对应 `Failed to load resource: the server responded with a status of 404 (NOT FOUND)`。页面无 favicon，属静态资源缺失，不影响功能；可忽略或补 favicon。

### 8.3 自动化脚本选择器问题（已修正，非产品缺陷）

首次运行自动化脚本时，`button:has-text("查询")` 同时匹配导航“采集与查询”、总览“查询并绘图”、数据页“查询”和文献页“查询新闻”，实际点到了导航，`/api/data/query` 未触发，等待 `#queryMsg` 文本超时。改用精确 `button[onclick="queryData(0)"]` 等选择器后全部通过。该问题只存在于 QA 脚本，不影响产品。

## 9. 需要用户处理/注意的环境项

以下均**不阻断**本次 D05/D08/D09/D10/D11 验收；前两项建议用户确认。

1. **5000 端口残留旧服务**：本机 `5000` 上仍有 2026-12-10 启动的旧 `app.py`（PID 12312），其 `/api/health` 返回 `llm_configured: false`。如果打开 `http://127.0.0.1:5000` 会看到旧版本/旧配置，容易误判 LLM 不可用。
   - 检查：`netstat -ano | findstr :5000`
   - 处理：确认不需要后 `taskkill /PID 12312 /F`；日常验收统一用 `5100`（文件模式）或 `5101`（MySQL 模式）。
2. **MySQL 依赖**：`DATA_MODE=mysql` 需要本机 3306 的 MySQL 服务保持运行（当前已运行，PID 7432）。默认文件模式无需 MySQL；若换机器演示 MySQL，需要先启动数据库并配置 `.env`/DB 连接。
3. **LLM key**：当前 `.env` 中的 DeepSeek key 有效（长度 35、`sk-` 前缀），D09 已真实调用成功。若 key 被轮换/删除，LLM 模式会失败；不要把 `.env` 提交到仓库。
4. **D05 上传目录权限**：本轮已成功；若在受限沙箱/其他机器出现 `PermissionError`，需要保证 Flask 临时上传目录可写。
5. **Git 打包/提交**：当前分支仅 10 个文件被 Git 跟踪，项目其余文件（包括 `docs/report/D/qa-*`）均为未跟踪状态；这是既有工作区状态。提交/打包前需要队长或用户统一 `git add`，本次验收未执行任何提交。

## 10. 改动范围声明

本次任务新增/覆盖的文件全部在 `docs/report/D/`：

- `qa-00`～`qa-29` 共 30 张 PNG
- `qa-browser-log.json`（页面文本、控制台错误、失败请求）
- `qa-export-3companies.csv`（多选导出样例）
- `qa_notes.md`（本文件）

未改动 `app.py`、`web/`、`analysis/`、`risk/`、`data_service/`、`tests/` 及 `docs/report/D/V1_V2_report_material.md`；`git status` 中没有任何已跟踪文件的修改。
