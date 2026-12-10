# 成员 D V1/V2 报告素材

负责人：TODO（姓名/学号）

## 负责范围与实现内容

- 按开发规范第 10 节，成员 D 负责 `web/` 页面、静态资源和模板、D 模块测试及 `docs/report/D/` 报告材料。本轮只改了这些目录/文件，没有调整公共数据字段、其他成员模块或既有 API。
- 工作台通过现有接口展示企业筛选、行业筛选、行情、指标、统计、图谱、风险模拟、PDF 上传、事件分析、数据采集/分页查询及模型训练/预测/评估。
- 十类图表的数据映射：K 线使用 OHLC；趋势使用指标接口；风险排名使用用户提交模拟的排名；产业环节环图按企业接口返回的 `stage_id` 计数；热力图使用统计接口 `correlation.labels/matrix`；雷达图使用画像 `metrics` 中的横截面 z 值；散点图使用返回的收益/波动；箱线图从返回的收益率分布计算五数概括；关系图使用图谱节点、边、来源与证据字段；桑基图使用模拟边的非负 `abs_contribution`，并在提示中显示贡献正负号。
- 无记录的图表显示空数据提示，不生成示例金融记录。风险模拟图明确标注为基于假设权重的情景指数。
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

## 测试记录（2026-12-09）

- `python -m pytest tests/test_web.py -q`：**9 passed**。覆盖工作台页面、本地 ECharts 资源、CSV/JSON/Excel 文件内容及 MIME、错误参数响应。Excel 测试使用 openpyxl 重新打开附件验证表头和记录。
- `node --check $env:TEMP\finripple-web-check.js`：**通过**。该文件从模板脚本区临时提取，语法检查不修改仓库代码。
- 当前文件模式冒烟：`GET /api/export?dataset=stocks&format=json&start_date=2025-01-01&end_date=2025-01-10` 返回 **HTTP 200**、`application/json; charset=utf-8`，附件名 `finripple-stocks.json`，响应体 31,541 字节。
- `python -m pytest -q`：**53 passed, 3 failed**。失败项：
  - `tests/test_analysis.py::test_ml_classification_flow` 与 `test_ml_regression_and_clustering_flow`：测试 monkeypatch 指定的模型目录不存在，模型保存抛 `FileNotFoundError`。
  - `tests/test_data.py::test_real_pdf_upload_idempotent`：样本 PDF 上传返回 400。
- 上述三项发生于 analysis/data 模块，本轮没有修改其代码；全量测试未通过，不能作为整仓通过验收。
- `.git` 路径不是可用的 Git 工作区（`git status` 返回 `fatal: not a git repository`），因此无法提供本轮 Git 状态或提交信息。

## 未完成项与联调事项

- 当前统计 API 不提供财务绝对值以外的额外指标，页面画像按已有 `metrics` z 值绘制；样本不足时由统计返回字段和空图提示体现，不补造数据。
- 聚类评估按当前上游载荷的 `series.cluster_id` 绘制测试样本分组数，并在结果文本中展示 `metrics.centers`。中心向量各维对应的特征顺序依赖模型元数据/契约，页面不会自行命名或编造维度。
- Excel/CSV/JSON 已由 D 专项测试验证；PDF、外网采集、MySQL 查询和机器学习端到端依赖上游模块/服务，当前全量测试中的失败仍需对应负责人修复。
- 本轮没有浏览器自动化运行环境，因此未声称完成真实浏览器点击验收或截图采集；交互功能依据现有 API 契约实现，实际运行方式为 `python app.py`。
