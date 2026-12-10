# 成员 D V1/V2 报告素材

负责人：TODO（姓名/学号）

姓名和学号未在仓库材料中提供，按 `AGENT.md` 及开发规范保留 TODO；需成员 D 本人填写。

## 负责范围与实现内容

- 按开发规范第 10 节，成员 D 负责 `web/` 页面、静态资源和模板、D 模块测试及 `docs/report/D/` 报告材料。本轮另按用户明确要求更新了 README 当前状态和规范中的 D 任务复选框；没有调整公共数据字段或 B/C 的业务代码。
- 工作台通过现有接口展示企业筛选、行业筛选、行情、指标、统计、图谱、风险模拟、PDF 上传、事件分析、数据采集/分页查询及模型训练/预测/评估。
- 十类图表的数据映射：K 线使用 OHLC；趋势使用指标接口；风险排名使用用户提交模拟的排名；产业环节环图按企业接口返回的 `stage_id` 计数；热力图使用统计接口 `correlation.labels/matrix`；雷达图使用画像 `metrics` 中的横截面 z 值；散点图使用返回的收益/波动；箱线图从返回的收益率分布计算五数概括；关系图使用图谱节点、边、来源与证据字段；桑基图使用模拟边的非负 `abs_contribution`，并在提示中显示贡献正负号。
- 无记录的图表显示空数据提示，不生成示例金融记录。风险模拟图明确标注为基于假设权重的情景指数。
- 风险模拟结果增加传播路径表，展示目标、节点路径、有效系数、路径贡献和边 ID；实际文件模式 API 冒烟返回 5 条路径供页面渲染。
- 页面初始化读取 `/api/health`：文件模式提示本地快照/离线分析可用、MySQL 未启用，并说明采集仍取决于网络/外部站点；MySQL 模式显示数据库模式提示。
- 多公司分析中，统计图按选中公司集合查询；K 线和趋势使用单独选择的代表企业，页面同时显示代表企业名称与代码，避免将一家公司行情误认为汇总行情。
- 行情分页请求遵守接口 `limit <= 1000`；趋势图将日收益率百分比和前复权价格分置左右坐标轴，避免收益序列被价格尺度压扁。
- 总览支持企业名称/代码搜索；查询开始时先清空旧图，错误或筛选无记录时保持空态；API 请求显示统一处理中状态，窗口变化时重设 ECharts 尺寸。
- 数据导出区可选择企业、行情、财务、新闻或文献数据集，再下载 CSV/Excel/JSON；PNG 使用当前页可见图表导出。
- 图谱节点点击详情中的来源地址显示为仅允许 HTTP/HTTPS 的可点击链接，并以新标签页打开。
- 分类混淆矩阵坐标轴从服务端矩阵维数生成；聚类图按 `series.cluster_id` 显示分组样本数，中心向量保留为服务端原始结果。
- 新增契约路径 `GET /api/export?dataset=stocks&format=csv`，经当前 Repository 读取 companies、stocks、financials、news、documents，支持 `csv`、`xlsx`、`json` 及股票代码、日期、关键词筛选。附件使用真实下载响应及对应 MIME 类型。
- PDF 上传、采集、模型及事件分析仍依赖上游 API、本地数据或外部服务，页面呈现实际响应/错误，不用前端夹具冒充运行结果。

## 运行方式和接口样例

```powershell
python app.py
```

浏览器访问 `http://127.0.0.1:5000/`。静态 ECharts 使用仓库内 `web/static/vendor/echarts.min.js`。

```http
GET /api/export?dataset=stocks&format=xlsx&stock_code=300750.SZ&start_date=2025-01-01&end_date=2025-12-31
```

成功时响应为 Excel 附件，文件名形如 `finripple-stocks.xlsx`。可用 `format=csv` 或 `format=json`。缺少参数、数据集或格式不支持、日期不合法、起止日期反向时返回 HTTP 400 和契约错误结构：

```json
{"code":400,"message":"format 必须为 csv、xlsx 或 json","data":null}
```

行情导出默认遵循 Repository 的普通行情读取行为；收益率分析由分析 API 标注的 `adjust_type` 决定。没有为导出私自新增复权查询字段。

## 测试记录（2026-12-10）

- `python -m pytest tests/test_web.py -q`：**9 passed**。覆盖工作台页面、本地 ECharts 资源、CSV/JSON/Excel 文件内容及 MIME、错误参数响应。Excel 测试使用 openpyxl 重新打开附件验证表头和记录。
- `python -m pytest -q --basetemp=.pytest-temp-d`：**55 passed, 1 failed**。将 pytest 临时目录放在可写仓库路径后，两项 ML 训练流程通过；唯一失败为真实 PDF 上传，环境中缺少 `pdfplumber`，B 路由将该依赖异常统一报告为“PDF 无法解析”。
- 单独复跑 `test_ml_classification_flow` 和 `test_ml_regression_and_clustering_flow`（同一仓库内 `--basetemp`）：**2 passed**。默认 pytest 的 `%TEMP%` 位于沙箱不可写目录，模型目录创建/写入失败；可写 basetemp 后测试通过。未改动 C 代码。
- 页面数据导出浏览器检查：选择“企业”数据集并触发 CSV 下载，生成 `finripple-companies.csv`（1,081 字节）；触发当前图 PNG 下载，生成 `finripple-kline.png`（28,173 字节）。两份 PNG 均已用图像查看器打开检查。
- `node --check $env:TEMP\finripple-web-check.js`：**通过**。该文件从模板脚本区临时提取，语法检查不修改仓库代码。
- 当前文件模式冒烟：`GET /api/export?dataset=stocks&format=json&start_date=2025-01-01&end_date=2025-01-10` 返回 **HTTP 200**、`application/json; charset=utf-8`，附件名 `finripple-stocks.json`，响应体 31,541 字节。
- Chrome 158 headless 浏览器操作：文件模式提示正确；风险模拟实际返回并显示 5 条路径；代表企业总览的行情/指标各 8 条；页面 10 个图表画布均已渲染；企业搜索“比亚迪”筛出 1 项；非法日期查询清空旧图并显示错误；采集/查询中心读取行情第 1 页（100 条/总数 7,270）；新闻查询显示 60 条可选项；图谱点击企业节点显示详情及可点击来源链接。
- 图表 PNG 验收：浏览器下载的 PNG 文件在成员 D 报告目录中实际存在，大小 28,173 字节，已打开确认可读。
- Git 核对：`git status --short --branch` 正常返回分支 `main` 与工作区变更；`git log -1 --oneline` 返回 `7482c6b version1`。之前关于“不是 Git 工作区”的描述不准确，已更正。

## 未完成项与联调事项

- 当前统计 API 不提供财务绝对值以外的额外指标，页面画像按已有 `metrics` z 值绘制；样本不足时由统计返回字段和空图提示体现，不补造数据。
- 聚类评估按当前上游载荷的 `series.cluster_id` 绘制测试样本分组数，并在结果文本中展示 `metrics.centers`。中心向量各维对应的特征顺序依赖模型元数据/契约，页面不会自行命名或编造维度。
- 成员 D 任务状态：D01–D04、D06、D07 已根据本轮代码和浏览器/文件验证在 `FinRipple_DEV_SPEC.md` 勾选；D05 因缺 `pdfplumber` 未勾选；D08 仅完成本地查询浏览器验证，实际采集和 MySQL 闭环未验，未勾选；D09 事件抽取、D10 页面模型流程及 D11 全链路验收未完成，未勾选。
- 浏览器截图已保存并检查可打开：`docs/report/D/risk-paths.png`、`docs/report/D/overview-multi-company.png`。PNG 导出文件为 `docs/report/D/finripple-kline.png`。
- 尚未完成 MySQL 环境下采集/查询、联网爬取写入、事件抽取和模型训练页面的完整浏览器流程；本轮没有修改 B/C 的代码，也没有用夹具冒充这些联调结果。
- 成员姓名和学号未在仓库中查到可信记录，故按规范保留 TODO；需成员 D 本人补充，不能代为编造。
