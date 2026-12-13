# FinRipple D10/D11 浏览器验收与环境阻塞清单

- 验收时间：历史轮 2026-12-11 16:25–16:38；t3 复验 21:40–22:05；t6 阻断项复验 22:12–23:16（Asia/Shanghai）
- 代码版本：历史验收 @ `6216aa8`；修复复验 @ `327c5dc`（style(web): complete page-level workflow and collection query）
- 文件模式服务：历史轮 `http://127.0.0.1:5100`；修复复验 `http://127.0.0.1:5110`（`data_mode=file`）
- MySQL 模式服务：历史轮 `http://127.0.0.1:5101`，`data_mode=mysql`；2026-12-11 23:40 复核本机 MySQL 8.0.44（3306/PID 7432）可用，查询 `stocks` 总数 7,270；对应旧 UI 截图已移除。
- 浏览器：Google Chrome（Playwright 1.66，headless；历史轮 viewport 1600×1000，复验 1440×960/1280×960/390×844）
> **2026-12-13 清理说明：旧 UI 的 `qa-*`、`after-fix-*`、`finripple-*`、`overview-multi-company.png`、`risk-paths.png` 已全部从仓库移除。本文后续出现这些文件名仅作历史记录，不再对应仓库文件；当前界面证据见 `redesign-*.png`。**

- 验收范围：历史轮只做浏览器/API 验收与记录；修复轮按 t1/t2 审计缺口修改 D 所属 `web/`、`tests/test_web.py`、`docs/report/D/`，并用真实 API/浏览器复验。**2026-12-13 清理：旧 UI 的 `qa-*`、`after-fix-*`、`finripple-*`、`overview-multi-company.png`、`risk-paths.png` 已从仓库移除；本文保留历史测试结论与日志，当前界面证据以 `redesign-*.png` 为准。**

## 0. 结论摘要

| 项目 | 结论 | 主要证据 |
| --- | --- | --- |
| D10 训练/评估/预测 | 通过（三种模型均真实训练成功） | qa-24、qa-25、qa-26、qa-27；`/api/ml/*` 均 200 |
| D11 全流程 | 通过（总览→图谱→情景→采集→查询→文献/事件→模型） | qa-01～qa-29；页面文本与接口日志 |
| 离线/文件模式提示 | 通过 | qa-00；提示“当前为文件模式…” |
| MySQL 模式（D08） | 查询通过；qfq 指标/统计受限 | qa-28、qa-29；`after-fix-mysql-query.png` 总数 7270；`after-fix-mysql-overview.png` 显示 502 空态 |
| D05 真实 PDF | 通过 | qa-21；上传真实 PDF 返回 2 页、1,293 字 |
| D08 联网采集 | 通过（历史轮真实入库） | qa-20；新闻 2 条、公告 5 条；本轮未重跑写库采集 |
| D09 LLM key | 通过（本机 `.env` 已配置） | qa-23；`analysis_mode=llm_api`、`model_version=deepseek-chat` |
| D08 查询分页 | 通过（按页大小推进、首/末页禁用、无重复） | `qa-browser-log-after-fix.json`：stocks 73/73 页遍历、news 1/1 页；见第 11 节 |
| D08 空结果导出 | 通过（CSV/XLSX 仍带 13 列表头） | 浏览器实测 121 字节（BOM 3 + UTF-8 表头 118 字符）、13 列；`tests/test_web.py` 四条空结果导出用例（含字节/表头行为） |
| D10 聚类中心 | 通过（2 簇 × 8 维中心表 + 簇规模柱状图） | `after-fix-model-clustering-centers.png`；见第 11 节 |
| 浏览器控制台 | 已修复并复验 0 pageerror / 0 console error | `qa-browser-log-after-fix.json`（10/10 checks）；见 8.1、第 11 节 |

**功能流程没有失败项。** 唯一失败类记录是 ECharts 在切换页签时产生的非阻断 `pageerror`；另有 favicon 404 和一次自动化脚本选择器问题，均在下方给出原文与复现方式。

## 1. 历史页面/图表截图清单（30 张，文件已移除）

以下为历史轮文件名；文件已移除，命令和页面文本同时记录在 `qa-browser-log.json`。

- 模式与总览：`qa-00-offline-mode-notice.png`、`qa-01-overview-multi-company.png`、`qa-02-export-selection.png`、`qa-11-export-done.png`、`qa-16-overview-with-simulation.png`
- 总览图表：`qa-03-chart-kline.png`、`qa-04-chart-trend.png`、`qa-05-chart-pie.png`、`qa-06-chart-heatmap.png`、`qa-07-chart-radar.png`、`qa-08-chart-scatter.png`、`qa-09-chart-box.png`、`qa-10-chart-relation.png`、`qa-17-chart-rank.png`、`qa-18-chart-sankey.png`
- 图谱/传导/情景：`qa-12-risk-graph.png`、`qa-13-risk-simulation.png`、`qa-14-risk-paths.png`、`qa-15-risk-sankey.png`
- 采集与查询：`qa-19-collection-query.png`、`qa-20-collection-crawl.png`、`qa-28-mysql-mode.png`、`qa-29-mysql-query.png`
- 文献/事件：`qa-21-documents-pdf.png`、`qa-22-documents-event-rule.png`、`qa-23-documents-event-llm.png`
- 模型：`qa-24-model-classification.png`、`qa-25-model-regression.png`、`qa-26-model-clustering.png`、`qa-27-model-predict.png`

历史记录显示 30 张覆盖 8 个以上页面/图表，满足 D10/D11 的截图数量要求；截图文件已移除。`qa-export-3companies.csv` 为页面“导出 CSV”实际下载文件（重算：2,181 行数据、13 列、3 个代码各 727 行）；`qa-browser-log.json` 已按磁盘事实重建为证据索引（30 张 PNG 的 bytes/mtime/sha256/尺寸/非纯色校验，见 8.1）。

历史修复轮 9 张截图（均已移除；`viewport` 与全页标记见日志）：

- `after-fix-overview-1440.png`（总览 1440 全页）
- `after-fix-collection-pagination.png`（stocks 第 73/73 页，上一页可用、下一页禁用）
- `after-fix-collection-crawl-limit.png`（新闻页数控件 max=1；输入 3 保留原值并显示错误）
- `after-fix-model-clustering-centers.png`（聚类中心 2×8 表 + 簇规模图）
- `after-fix-390-overview.png`、`after-fix-390-risk.png`、`after-fix-390-documents.png`、`after-fix-390-collection.png`、`after-fix-390-models.png`（390×844 五页签全页；collection 为查询 100 行后的结果表，models 为真实聚类中心表，均在卡片内横向滚动）

历史 30 张截图与修复轮截图均已于 2026-12-13 从仓库移除；`qa-28/29` 仅保留历史记录。2026-12-11 23:40 本机 MySQL 8.0.44 复核记录（截图已移除）：MySQL 模式提示与 qfq 502 空态；`stocks` 总数 7,270，第 1/73 页。

> 注：390 全页截图由 Playwright `fullPage` 拼接，吸顶导航会出现在其滚动停留的位置（截图工具对 `position:sticky` 的行为），不是布局错位；横向是否溢出以日志 `mobile390` 的 `docScrollWidth/bodyScrollWidth` 为准。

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

2026-12-11 23:40 复核（MySQL 8.0.44）：`/api/health` 返回 200、`data_mode=mysql`；`/api/data/query?dataset=stocks` 返回 `total=7270`；页面 `stocks` 查询显示“记录 1–100 / 总数 7270（第 1/73 页）”（历史 MySQL 截图已移除）。同时 `/api/indicators`、`/api/statistics` 返回 502，原因是当前库没有 `adjust_type=qfq` 行情；总览中依赖指标的图表显示接口返回的错误空态（`after-fix-mysql-overview.png`）。这不是 D 前端异常，需 B 导入 qfq 数据后复验。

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

## 8. 历史异常与证据一致性核对

### 8.1 ECharts 页签切换 pageerror（已修复，复验 0）

**历史现象（2026-12-11 16:32 历史轮）**：总览图表加载完成后切换页签，浏览器控制台出现：

```text
TypeError: Cannot read properties of null (reading '0')
    at Me (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:35:19252)
    at xP (http://127.0.0.1:5100/web-assets/vendor/echarts.min.js:45:490612)
```

历史轮 `qa-browser-log.json` 记录到 10 条同文案 `pageErrors`；根因是页签切换/窗口 resize 对 `display:none` 容器内的 ECharts 实例也执行 `resize()`。

**修复**：`c63f33b` 增加 `resizeVisibleCharts()`（`web/templates/index.html:733`），只对 `dom.offsetParent !== null` 的实例执行 `resize()`；页签切换（`:735`，`setTimeout(resizeVisibleCharts,20)`）与 window resize（`:734`）均接入该守卫。修复轮另补 `.chart-grid>*{min-width:0}`，使 390 宽下 canvas 不再撑开网格。

**复验命令（本轮 2026-12-11 21:55 真实执行）**：

```bash
node C:\Users\吴优\AppData\Local\Temp\qa-pw\t6-run.js
```

**复验结果**（完整 JSON 见 `docs/report/D/qa-browser-log-after-fix.json`）：

- 2 轮 × 7 种 viewport（1440/1280/390 交替）× 5 个页签切换，共 70 次切页 + resize，`pageErrors = 0`、`consoleErrors = 0`、`failedRequests = 0`；
- 10/10 checks 通过：总览 10 canvas、ECharts 切页/缩放序列（70 次）、news 1/1 页按钮禁用、stocks 73/73 页遍历无重复、末页回退到 7101–7200、新闻页数输入 3 保留原值并显示错误（采集请求 0 次）、公告页数 1–5 正常、空 CSV 13 列表头、聚类中心 2×8 表、390×844 五页签实测（overview/risk/documents/collection 查询/models 聚类表）`docScrollWidth=390` 且表格在卡片内滚动。

**旧日志修正说明**：旧 `qa-browser-log.json` 的 `steps.bytes` 与磁盘不符（qa-00 记 6816B，实为 50777B）、`finishedAt=08:32:56Z` 早于 qa-00/19/20/27 的 mtime、`steps` 仅 29 条缺 qa-28/29、文本字段乱码。现已重建为**磁盘事实证据索引**：30 张 PNG 的 bytes/mtime/sha256/宽高/非纯色校验全部来自当前文件（0 张空白），下载 CSV 重算 2,181 行/13 列/3 代码，历史轮 10 条 pageerror 与“修复后为 0”的口径分别记录，不再混用。

### 8.2 favicon 404（已消除）

历史轮服务端日志有 `GET /favicon.ico 404`，浏览器控制台对应一条 `Failed to load resource: ... 404`。本轮在 `web/templates/index.html` `<head>` 增加 `<link rel="icon" href="data:,">`，复验 `consoleErrors=0`，不再发起 favicon 请求。

### 8.3 自动化脚本选择器问题（已修正，非产品缺陷）

首次运行自动化脚本时，`button:has-text("查询")` 同时匹配导航“采集与查询”、总览“查询并绘图”、数据页“查询”和文献页“查询新闻”，实际点到了导航，`/api/data/query` 未触发，等待 `#queryMsg` 文本超时。改用精确 `button[onclick="queryData(0,true)"]` 等选择器后全部通过。该问题只存在于 QA 脚本，不影响产品。

## 9. 需要用户处理/注意的环境项

以下均为历史环境说明，不阻断 D05/D08/D09/D10/D11 验收；前两项建议用户确认。

1. **5000 端口残留旧服务**：本机 `5000` 上仍有 2026-12-10 启动的旧 `app.py`（PID 12312），其 `/api/health` 返回 `llm_configured: false`。如果打开 `http://127.0.0.1:5000` 会看到旧版本/旧配置，容易误判 LLM 不可用。
   - 检查：`netstat -ano | findstr :5000`
   - 处理：确认不需要后 `taskkill /PID 12312 /F`；日常验收统一用 `5100`（文件模式）或 `5101`（MySQL 模式）。
2. **MySQL 依赖**：`DATA_MODE=mysql` 需要本机 3306 的 MySQL 服务保持运行（当前已运行，PID 7432）。默认文件模式无需 MySQL；若换机器演示 MySQL，需要先启动数据库并配置 `.env`/DB 连接。
3. **LLM key**：当前 `.env` 中的 DeepSeek key 有效（长度 35、`sk-` 前缀），D09 已真实调用成功。若 key 被轮换/删除，LLM 模式会失败；不要把 `.env` 提交到仓库。
4. **D05 上传目录权限**：本轮已成功；若在受限沙箱/其他机器出现 `PermissionError`，需要保证 Flask 临时上传目录可写。
5. **Git 打包/提交**：历史轮 D 范围文件未跟踪；2026-12-11 已将 D 代码/测试/报告/QA 证据提交到 `feature/frontend`（A/B/C 代码与 `FinRipple_DEV_SPEC.md` 仍为未跟踪状态，未由 D 代提交）。打包前仍需队长统一确认全仓库 `git add` 范围。

## 10. 改动范围声明

历史轮只新增 `docs/report/D/qa-*` 证据；修复轮（t3 + t6 阻断项复修）按审计缺口修改以下 D 所属文件：

- `web/templates/index.html`：D08 分页/页数控件（t6：输入 3 保留原值并报错）、D10 聚类中心表、D05/D08 文案、空态局部渲染、390 网格/表格 `min-width:0` 与内部滚动（t6）、favicon data URI；
- `web/exporter.py`：空结果按数据集字段契约输出 CSV/XLSX 表头；
- `tests/test_web.py`：新增 13 条回归测试（41 passed；含 4 条可执行行为测试与 1 条 JS 注释规范守卫）；
- `web/templates/index.html` 补 45 个顶层 JS 函数的中文功能/参数/返回说明与关键分支行内注释（2026-12-11 用户复核项）；
- `docs/report/D/qa_notes.md`、`docs/report/D/qa-browser-log.json`、`docs/report/D/qa-browser-log-after-fix.json`、`docs/report/D/V1_V2_report_material.md`、`FinRipple_DEV_SPEC.md`；`after-fix-*.png` 等历史截图已移除。

未改动 `app.py`、`analysis/`、`risk/`、`data_service/`、`.env`、数据文件及 A/B/C 所属文件。

## 11. 审计缺口修复与复验（t3 + t6 阻断项复修，2026-12-11 21:40–23:20）

| 缺口 | 修复 | 复验证据 |
| --- | --- | --- |
| D08 分页 offset 截到 total-1、首末页按钮无 disabled（t2 中） | `PAGE_SIZE`/`pageOffsetFor()` 按页大小推进并收敛到末页；`updatePagination()` 在首/末页禁用按钮；查询按钮 `queryData(0,true)` 重置 offset | 浏览器真实遍历 stocks 73 页：offset 0→7200 无重复，第 73/73 页；上一页回到 7101–7200；news 62 条为 1/1 且按钮禁用（`qa-browser-log-after-fix.json`） |
| D08 新闻页数静默 cap 为 1、表单允许 1–5（t2 中） | `crawlPageLimit()` 新闻=1、公告=5；`syncCrawlPageLimit()` 只同步 `min/max` 并提示（t6 移除了静默改 `value`）；`validateCrawlPages()` 超限抛中文错误，输入值保持不变 | 新闻 `max=1`；输入 3 时**保留 3** 并显示“新闻来源仅支持 1 页”，采集请求 0 次；公告 1–5 正常（日志 `crawl_pages_news_rejects_3_without_silent_clamp`） |
| D10 聚类中心只在原始 JSON（t2 中） | `renderClusterCenters()` 读取 `metrics.centers`/`cluster_sizes`，渲染 2 簇 × 8 特征中心表（含轮廓系数/k/样本数说明） | `after-fix-model-clustering-centers.png`；表格 2 行×10 列，中心值 -0.0379～1.0234（日志 `cluster_centers_rendered_as_table`） |
| D11 证据链不一致（t1 中 / t2 中） | 重跑 ECharts 切页 + 7 种 viewport × 5 页签，0 pageerror；重建 `qa-browser-log.json` 为磁盘事实索引；新增 `qa-browser-log-after-fix.json`；补齐 390 五页签截图与实测数字 | 见 8.1；历史记录曾校验 30 张 PNG 可打开、非纯色并记录 sha256；文件已移除 |
| 空 CSV 仅 3 字节 BOM（t2 低） | `DATASET_COLUMNS` + `_columns()`：空结果按数据集 13 列/8 列契约输出表头 | 浏览器实测空 stocks CSV 121 字节（BOM 3 + UTF-8 表头 118 字符）、13 列；xlsx `max_row=1`；4 条 pytest 用例（含字节/表头行为断言） |
| 导出范围文案不一致（t1 低） | 文案改为“按已选企业导出数据集；未选企业时导出全部企业。”，与 `stock_codes` 实现同口径 | `test_page_export_scope_copy_matches_selected_companies` |
| 离线采集提示（t2 低） | 采集卡直接说明“联网采集依赖外部站点可达性；离线或站点不可达时采集不可用”，file 模式提示同步 | `test_page_crawl_page_limit_matches_backend` 与页面文案 |
| 总览单接口失败清空全部图表（t1 INFO） | `loadOverview()` 改 `Promise.allSettled` + 分块空态/`部分接口失败` 提示；init 的 companies/health 同样局部降级 | `test_page_overview_uses_allsettled_for_partial_render` |
| 390 截图仅首屏（t1 低） | 新增历史 `after-fix-390-*.png` 五页签截图（已移除）；`.split`/`.overview-layout` 子项补 `min-width:0`，表格改独立横向滚动容器 | 5 页签 `docScrollWidth=390`、表格内部滚动（日志 `mobile_390_all_five_tabs_no_horizontal_overflow`） |
| 前端 JS 函数无中文说明（用户 2026-12-11 复核） | 45 个顶层函数逐一补“功能/参数与返回”注释；模块注释保留项目/负责人 TODO/用途/实验；请求分发、空态、总览降级、模拟、分页、评估、导出、采集、聚类等关键分支补 `/* 关键逻辑：… */` | `node --check` 通过；`test_frontend_js_functions_have_chinese_documentation` 通过（41 passed） |

**测试口径**：41 条中 4 条为 t6 新增的**可执行行为测试**——Node 直接执行页面 `pageOffsetFor()` 校验分页偏移；stub DOM 执行页数校验并断言输入 3 保持原值、错误 class/文案出现；Flask client 校验空 CSV 的实际字节（BOM 3 + UTF-8 表头 118 字符 = 121 字节）与表头；`/api/data/query` offset 边界返回连续；另 1 条为 2026-12-11 新增的 JS 注释规范守卫，遍历 45 个顶层函数并检查 `// 功能：`、模块注释和 `/* 关键逻辑：`。其余为契约/源码静态断言，浏览器侧的真实 DOM 行为以 `qa-browser-log-after-fix.json` 的 10 项实测为准，二者不互相替代。

**测试**：`python -m pytest tests/test_web.py -q` → **41 passed**（9.04s）；`python -m pytest -q` → **88 passed, 4 warnings**（24.57s）。

**未解决/限制**：本机 MySQL 8.0.44 已运行（3306/PID 7432），MySQL 模式查询 `stocks` 总数 7,270（历史 MySQL 截图已移除）；但当前库缺少 `adjust_type=qfq` 行情，`/api/indicators`、`/api/statistics` 返回 502，总览部分图表呈空态（历史截图已移除），需成员 B 导入 qfq 后复验。爬虫联网采集与训练/预测会写库，未重跑（沿用历史 qa-20/24–27 真实证据）；图谱 4/14 节点无 `source_url` 属数据事实，未伪造。
