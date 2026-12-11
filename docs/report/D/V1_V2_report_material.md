# 成员 D V1/V2 报告素材

负责人：TODO（姓名/学号）

姓名和学号未在仓库材料中提供，按 `AGENT.md` 及开发规范保留 TODO；需成员 D 本人填写。

## 负责范围与实现内容

- 按开发规范第 10 节，成员 D 负责 `web/` 页面、静态资源和模板、D 模块测试及 `docs/report/D/` 报告材料。本轮另按用户明确要求更新了 README 当前状态和规范中的 D 任务复选框；没有调整公共数据字段或 B/C 的业务代码。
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
- 图谱节点点击详情中的来源地址显示为仅允许 HTTP/HTTPS 的可点击链接，并以新标签页打开。
- 分类混淆矩阵坐标轴从服务端矩阵维数生成；聚类图按 `series.cluster_id` 显示分组样本数，中心向量保留为服务端原始结果。
- 新增契约路径 `GET /api/export?dataset=stocks&format=csv`，经当前 Repository 读取 companies、stocks、financials、news、documents，支持 `csv`、`xlsx`、`json` 及股票代码、日期、关键词筛选。`stock_code` 接受六位数字或带交易所后缀并归一化，日期严格为 `YYYY-MM-DD`（不再接受 `20250101` 这类紧凑格式），非法参数返回 400；合法空结果返回 200 并以 `X-Result-Count: 0` 区分。附件使用真实下载响应及对应 MIME 类型。
- PDF 上传、采集、模型及事件分析仍依赖上游 API、本地数据或外部服务，页面呈现实际响应/错误，不用前端夹具冒充运行结果。

## 运行方式和接口样例

```powershell
python app.py
```

浏览器访问 `http://127.0.0.1:5000/`。静态 ECharts 使用仓库内 `web/static/vendor/echarts.min.js`。

```http
GET /api/export?dataset=stocks&format=xlsx&stock_code=300750.SZ&start_date=2025-01-01&end_date=2025-12-31
```

成功时响应为 Excel 附件，文件名形如 `finripple-stocks.xlsx`。可用 `format=csv` 或 `format=json`。缺少参数、数据集或格式不支持、日期不合法（包括 `20250101` 这类紧凑格式）、股票代码不合法、起止日期反向时返回 HTTP 400 和契约错误结构：

```json
{"code":400,"message":"format 必须为 csv、xlsx 或 json","data":null}
```

行情导出默认遵循 Repository 的普通行情读取行为；收益率分析由分析 API 标注的 `adjust_type` 决定。没有为导出私自新增复权查询字段。

## 测试记录（2026-12-10～11）

- `python -m pytest tests/test_web.py -q`：**21 passed, 1 warning**。新增覆盖 CSV 只声明一次 charset、UTF-8 BOM、Content-Disposition 文件名、`X-Result-Count`、六位代码归一化、企业代码过滤、合法空结果、五个数据集、非法代码/紧凑日期 400、页面逐图导出入口，以及图谱/桑基图 tooltip 的 `esc()` 转义入口。
- 全量 `python -m pytest -q`：**42 passed, 26 errors**，错误全部发生在使用 `tmp_path` 的测试 setup 阶段，为 Windows 沙箱拒绝扫描 pytest 创建的临时目录（`PermissionError: [WinError 5]`，路径 `%TEMP%\...\pytest-of-...`），不是断言失败；本环境无法完成这些测试。新增 tooltip 用例前改用 `--basetemp=.pytest-tmp-d2` 后为 41 passed/26 errors，并在 pytest 会话结束时扫描 basetemp 触发同样的 `PermissionError`；未修改测试或 B/C 代码来掩盖该环境问题。
- 本轮导出冒烟：`GET /api/export?dataset=companies&format=csv&stock_code=300750.SZ` 返回 **HTTP 200**、`text/csv; charset=utf-8`、`finripple-companies.csv`、`X-Result-Count: 1`，正文 147 字节；`stock_code=badcode` 与 `start_date=20250101` 均返回 400，错误信息分别为 `stock_code 无效：...` 与 `start_date 必须为 YYYY-MM-DD 日期`。
- 契约样例已新增 `docs/contracts/export_example.json`，记录成功、空结果、两类 400 响应和计数头。
- `node --check` 对从 `web/templates/index.html` 提取的内联脚本：**通过**。临时文件不写入仓库。
- 本轮复核修正：图谱、桑基图、散点图 tooltip 均经 `esc()` 转义；总览在未运行模拟时追加“排名/桑基图需先在风险传导页运行模拟”的提示；`python -m pytest tests/test_web.py -q` 为 **21 passed, 1 warning**。
- 本轮真实 PDF 冒烟：`pdfplumber 0.11.11` 已安装；测试客户端上传 `data/sample/pdf/e669d99607ed38fc6b48a7c99f381ddcc1f490c2991d0ce35c35ea1a469b84c0.pdf` 仍返回 500，堆栈为 `TemporaryDirectory` 下 `upload.pdf` 的 `PermissionError`，属当前 DSH 沙箱限制，不是业务断言；待普通 PowerShell 复验。
- 页面数据导出与截图仍为上一轮浏览器检查结果：生成 `finripple-companies.csv` 和 `finripple-kline.png`（28,173 字节），PNG 已打开确认可读；本轮改动未重新跑 Chrome 逐图导出，PNG 实际点击需在浏览器中复验。
- 上一轮 Chrome 158 headless 检查（改动前）覆盖：文件模式提示、风险模拟 5 条路径、代表企业行情/指标各 8 条、10 个图表画布、企业搜索“比亚迪”、非法日期空态、采集/查询分页、新闻 60 条、图谱节点详情与来源链接；本轮不再重复声称这些结果。
- Git 核对：当前位于 `feature/frontend` 分支；此前 D 代码已提交为 `d1b3304 feat(web): per-chart PNG export and strict export validation`，本轮 tooltip 转义和报告更新尚未提交，待复核后按流程提交；工作区仍有 A/B/C 等未跟踪文件，未由 D 代提交。

## 未完成项与联调事项

- 当前统计 API 不提供财务绝对值以外的额外指标，页面画像按已有 `metrics` z 值绘制；样本不足时由统计返回字段和空图提示体现，不补造数据。
- 聚类评估按当前上游载荷的 `series.cluster_id` 绘制测试样本分组数，并在结果文本中展示 `metrics.centers`。中心向量各维对应的特征顺序依赖模型元数据/契约，页面不会自行命名或编造维度。
- 成员 D 任务状态：D01–D04、D06、D07 已根据本轮代码和浏览器/文件验证在 `FinRipple_DEV_SPEC.md` 勾选；`pdfplumber 0.11.11` 已安装，但沙箱内真实 PDF 上传仍被临时目录权限阻断（HTTP 500，`data_service/routes.py:121-123` 的 `TemporaryDirectory` 写入/清理失败），D05 待普通 PowerShell 复验后再勾选；D08 仅完成本地查询浏览器验证，实际采集和 MySQL 闭环未验，未勾选；D09 事件抽取、D10 页面模型流程及 D11 全链路验收未完成，未勾选。
- 已验证可打开的截图/导出 PNG：`docs/report/D/risk-paths.png`、`docs/report/D/overview-multi-company.png`、`docs/report/D/finripple-kline.png`、`docs/report/D/finripple-pie.png`，共 4 个；仍少于 D11 的 V1≥8、V2≥10 要求。数据导出文件为 `docs/report/D/finripple-companies.csv`。
- 尚未完成 MySQL 环境下采集/查询、联网爬取写入、事件抽取和模型训练页面的完整浏览器流程；本轮没有修改 B/C 的代码，也没有用夹具冒充这些联调结果。
- 成员姓名和学号未在仓库中查到可信记录，故按规范保留 TODO；需成员 D 本人补充，不能代为编造。
